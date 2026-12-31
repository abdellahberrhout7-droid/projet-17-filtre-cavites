"""Modèle électromagnétique physique du filtre à cavités couplées par iris.

Topologie étudiée (guide rectangulaire WR-90, mode TE10 dominant) :

    Accès 1 -- Iris 0 -- Cavité 1 -- Iris 1 -- ... -- Cavité N -- Iris N -- Accès 2

Chaque iris inductif mince est modélisé par une admittance shunt
Y_j = -j s_j Y0 avec s_j = |B_j|/Y0 = (lambda_g/a) cot^2(pi d_j / 2a)
(formule de Collin), et chaque cavité par une section de ligne TE10 de
longueur L_i, avec pertes conductrices/diélectriques éventuelles.

 La réponse est obtenue par produit des matrices ABCD (2x2) et conversion
en paramètres S par rapport à l'impédance modale TE10 de référence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np

from .physique import GuideRectangulaire, GUIDE_WR90, ETA0
from .prototype import PrototypeChebyshev, abcd_to_s


@dataclass
class CahierDesCharges:
    """Spécifications du Projet 17."""

    f0: float = 10.0e9
    bw: float = 0.500e9
    il_max_db: float = 1.0
    rej_min_db: float = 30.0
    f_rej: tuple[float, float] = (9.0e9, 11.0e9)
    ripple_db: float = 0.1

    @property
    def delta(self) -> float:
        return self.bw / self.f0

    @property
    def bornes_utile(self) -> tuple[float, float]:
        """Bande utile : ±45 % de la bande passante, hors points à -3 dB."""
        return (self.f0 - 0.45 * self.bw, self.f0 + 0.45 * self.bw)


@dataclass
class FiltreIrisCavites:
    """Filtre physique à N cavités, N+1 iris inductifs."""

    largeurs_iris: np.ndarray      # d_0 ... d_N (m)
    longueurs_cavites: np.ndarray  # L_1 ... L_N (m)
    guide: GuideRectangulaire = field(default_factory=lambda: GUIDE_WR90)
    sigma: float | None = None     # None = parois parfaitement conductrices
    er: float = 1.0
    tan_delta: float = 0.0

    def __post_init__(self):
        self.largeurs_iris = np.asarray(self.largeurs_iris, dtype=float)
        self.longueurs_cavites = np.asarray(self.longueurs_cavites, dtype=float)
        if len(self.largeurs_iris) != len(self.longueurs_cavites) + 1:
            raise ValueError("Il faut exactement N+1 iris pour N cavités")
        if np.any(self.largeurs_iris <= 0) or np.any(self.largeurs_iris >= self.guide.a):
            raise ValueError("Chaque ouverture d'iris doit vérifier 0 < d < a")
        if np.any(self.longueurs_cavites <= 0):
            raise ValueError("Les longueurs de cavité doivent être positives")

    @property
    def n(self) -> int:
        return len(self.longueurs_cavites)

    def susceptances(self, f: np.ndarray) -> np.ndarray:
        """Susceptances normalisées s_j(f) = |B_j|/Y0 de chaque iris (N+1, F)."""
        f = np.atleast_1d(np.asarray(f, dtype=float))
        return np.array([self.guide.susceptance_iris(d, f, self.er)
                         for d in self.largeurs_iris])

    def simuler(self, f: np.ndarray) -> dict[str, np.ndarray]:
        """Calcule S11, S21 et grandeurs associées sur la grille de fréquences f."""
        f = np.atleast_1d(np.asarray(f, dtype=float))
        p = self.guide.parametres(f, self.er, self.tan_delta, self.sigma)
        beta = p["beta"]
        alpha = p["alpha"]
        z_te = p["z_te"]
        z_ref = ETA0 / np.sqrt(self.er) / np.sqrt(np.maximum(1 - (p["fc"] / f) ** 2, 1e-12))
        y_ref = 1.0 / z_ref
        gamma = alpha + 1j * beta
        s_iris = self.susceptances(f)

        # Cascade ABCD récursive (évite l'overhead de np.matmul sur des 2x2)
        a = np.ones_like(f, dtype=complex)
        b = np.zeros_like(f, dtype=complex)
        c = np.zeros_like(f, dtype=complex)
        d = np.ones_like(f, dtype=complex)

        for j in range(self.n + 1):
            # iris : admittance shunt Y = -j s_j Y_ref
            y = -1j * s_iris[j] * y_ref
            a, b, c, d = a + b * y, b, c + d * y, d
            if j < self.n:
                # cavité : ligne de longueur L, constante gamma
                gl = gamma * self.longueurs_cavites[j]
                ch, sh = np.cosh(gl), np.sinh(gl)
                # [[a,b],[c,d]] @ [[ch, Z0 sh],[sh/Z0, ch]]
                a2 = a * ch + b * (sh / z_te)
                b2 = a * (sh * z_te) + b * ch
                c2 = c * ch + d * (sh / z_te)
                d2 = c * (sh * z_te) + d * ch
                a, b, c, d = a2, b2, c2, d2

        m = np.empty(f.shape + (2, 2), dtype=complex)
        m[..., 0, 0], m[..., 0, 1] = a, b
        m[..., 1, 0], m[..., 1, 1] = c, d
        s11, s21 = abcd_to_s(m, z_ref, z_ref)
        return {
            "f": f, "s11": s11, "s21": s21,
            "s11_db": 20.0 * np.log10(np.maximum(np.abs(s11), 1e-12)),
            "s21_db": 20.0 * np.log10(np.maximum(np.abs(s21), 1e-12)),
            "s_iris": s_iris,
            "alpha": alpha, "beta": beta, "z_te": z_te, "lambda_g": p["lambda_g"],
        }


def evaluer_cdc(res: dict[str, np.ndarray], cdc: CahierDesCharges) -> dict:
    """Compare les résultats simulés au cahier des charges du Projet 17."""
    f, s21_db, s11_db = res["f"], res["s21_db"], res["s11_db"]
    f0 = cdc.f0
    # Points à -3 dB dans la fenêtre [f0 - 1.5 BW, f0 + 1.5 BW]
    win = (f >= f0 - 1.5 * cdc.bw) & (f <= f0 + 1.5 * cdc.bw)
    fw, sw = f[win], s21_db[win]
    above = fw[sw >= -3.0]
    if len(above) >= 2:
        f_min, f_max = above.min(), above.max()
        bw_3db = f_max - f_min
        f_3db = 0.5 * (f_min + f_max)
    else:
        f_min = f_max = f_3db = bw_3db = np.nan

    lo, hi = cdc.bornes_utile
    inband = (f >= lo) & (f <= hi)
    il_max = -s21_db[inband].min() if np.any(inband) else np.nan
    rl_min = s11_db[inband].max() if np.any(inband) else np.nan
    rej = {}
    for fr in cdc.f_rej:
        rej[fr] = float(s21_db[np.argmin(np.abs(f - fr))])

    conforme = (
        abs(f_3db - f0) <= 0.05 * cdc.bw
        and abs(bw_3db - cdc.bw) <= 0.10 * cdc.bw
        and il_max < cdc.il_max_db
        and all(v <= -cdc.rej_min_db for v in rej.values())
    )
    return {
        "f_3db": f_3db, "bw_3db": bw_3db, "il_max_db": il_max,
        "rl_min_db": rl_min, "rejection_db": rej, "conforme": bool(conforme),
        "f_min_3db": f_min, "f_max_3db": f_max,
    }


def parametres_inverseurs(n: int, f0: float, bw: float, ripple_db: float) -> dict:
    """Synthèse exacte des inverseurs J_i d'un filtre de Chebyshev à n cavités.

    La bande `bw` est la bande à -3 dB du cahier des charges : la bande
    d'ondulation du prototype vaut delta_r = (bw/f0)/Omega_3dB avec
    Omega_3dB = cosh(arccosh(1/eps)/n).  Les inverseurs normalisés sont
        J_0 = sqrt(delta_r * b / g_1),  J_i = delta_r * b / sqrt(g_i g_{i+1}),
        J_N = sqrt(delta_r * b / (g_N GL)),   b = pi/2 (pente d'un guide λg/2).
    """
    proto = PrototypeChebyshev.from_specs(n, ripple_db)
    eps = proto.epsilon
    omega_3db = np.cosh(np.arccosh(1.0 / eps) / n)
    delta_r = (bw / f0) / omega_3db
    beta = 2.0 * np.arcsinh(1.0 / eps)
    gam = np.sinh(beta / (2.0 * n))
    a = np.sin((2.0 * np.arange(1, n + 1) - 1.0) * np.pi / (2.0 * n))
    b = gam**2 + np.sin(np.arange(1, n + 1) * np.pi / n) ** 2
    g = [2.0 * a[0] / gam]
    for k in range(1, n):
        g.append(4.0 * a[k - 1] * a[k] / (g[k - 1] * b[k - 1]))
    g = np.array(g)
    gl = proto.gl
    bres = np.pi / 2.0
    j_inv = np.empty(n + 1)
    j_inv[0] = np.sqrt(delta_r * bres / g[0])
    for i in range(n - 1):
        j_inv[i + 1] = delta_r * bres / np.sqrt(g[i] * g[i + 1])
    j_inv[-1] = np.sqrt(delta_r * bres / (g[-1] * gl))
    return {"prototype": proto, "omega_3db": omega_3db, "delta_r": delta_r,
            "j_inv": j_inv, "b_slope": bres,
            "s_at_f0": 1.0 / j_inv - j_inv,
            "theta_at_f0": np.pi - np.arctan(2.0 / (1.0 / j_inv - j_inv))}


def cible_cohn(f: np.ndarray, cdc: CahierDesCharges, n: int,
               ripple_db: float = 0.003, scale: float = 1.0) -> np.ndarray:
    """Réponse de référence |S21| avec la transformation de fréquence de Cohn.

    Un iris inductif a une réactance X/Z0 = 1/s proportionnelle à lambda_g0/lambda_g ;
    la réponse du filtre physique est donc symétrique sur une échelle de
    longueur d'onde libre lambda (proportionnelle à 1/f) et non sur une échelle
    de fréquence linéaire (Cohn, Proc. IRE 45, 1957, eq. 4).  On utilise
        Omega(f) = (1/f - 1/f0) / a,   a = |1/f_3dB - 1/f0| / Omega_3dB .
    """
    proto = PrototypeChebyshev.from_specs(n, ripple_db)
    omega_3db = np.cosh(np.arccosh(1.0 / proto.epsilon) / n)
    f_3db = cdc.f0 - 0.5 * cdc.bw * scale
    a = abs(1.0 / f_3db - 1.0 / cdc.f0) / omega_3db
    return proto.reponse_chebyshev_analytique((1.0 / np.asarray(f, dtype=float)
                                               - 1.0 / cdc.f0) / a)


def cible_chebyshev(f: np.ndarray, cdc: CahierDesCharges, n: int) -> np.ndarray:
    """Réponse de référence |S21| de Chebyshev (variable f/f0 - f0/f)."""
    proto = PrototypeChebyshev.from_specs(n, cdc.ripple_db)
    om = (f / cdc.f0 - cdc.f0 / f) / cdc.delta
    return proto.reponse_chebyshev_analytique(om)


def optimiser_iris(filtre: FiltreIrisCavites, cdc: CahierDesCharges,
                   grille: np.ndarray | None = None,
                   symetrique: bool = False, iterations: int = 150,
                   target_ripple_db: float | None = None,
                   scale: float = 1.0) -> tuple[FiltreIrisCavites, dict]:
    """Optimisation par Gauss-Newton amorti (Levenberg-Marquardt) des iris et cavités.

    La fonction objectif est l'écart en dB entre |S21| du modèle physique
    (iris inductifs + sections de guide TE10, pertes incluses) et la cible de
    Chebyshev exprimée dans la variable de Cohn (lineaire en lambda).  La
    dispersion des iris etant asymetrique en frequence, les N+1 ouvertures et
    les N longueurs sont optimisees librement (symetrique=False par defaut).
    """
    n = filtre.n
    g = filtre.guide
    if grille is None:
        grille = np.linspace(cdc.f0 - 1.4 * cdc.bw, cdc.f0 + 1.4 * cdc.bw, 281)
    ripple = 0.003 if target_ripple_db is None else target_ripple_db
    cible_db = 20.0 * np.log10(np.maximum(
        cible_cohn(grille, cdc, n, ripple, scale), 1e-5))

    n_iris = (n + 2) // 2 if symetrique else n + 1
    n_cav = (n + 1) // 2 if symetrique else n

    def unpack(x):
        ls = np.exp(x[:n_iris])
        ds = x[n_iris:] * 1e-3
        if symetrique:
            largeurs = np.array([ls[min(j, n - j)] for j in range(n + 1)])
            longueurs = np.array([ds[min(i, n - 1 - i)] for i in range(n)])
        else:
            largeurs, longueurs = ls, ds
        return largeurs, longueurs

    def pack(largeurs, longueurs):
        if symetrique:
            ls = np.array([largeurs[min(j, n - j)] for j in range(n_iris)])
            ds = np.array([longueurs[min(i, n - 1 - i)] for i in range(n_cav)]) * 1e3
        else:
            ls, ds = largeurs, np.asarray(longueurs) * 1e3
        return np.concatenate([np.log(ls), ds])

    def residu(x):
        ld, lc = unpack(x)
        f_iris = FiltreIrisCavites(ld, lc, filtre.guide, filtre.sigma, filtre.er, filtre.tan_delta)
        s21_db = f_iris.simuler(grille)["s21_db"]
        return np.clip(s21_db, -70.0, 0.0) - cible_db

    x = pack(filtre.largeurs_iris, filtre.longueurs_cavites)
    lam = 1e-3
    hist = []
    for _ in range(iterations):
        r = residu(x)
        cost = float(r @ r)
        hist.append(cost)
        m = len(x)
        j_mat = np.empty((len(r), m))
        for k in range(m):
            xp = x.copy()
            h = 1e-5 * max(abs(xp[k]), 0.1)
            xp[k] += h
            j_mat[:, k] = (residu(xp) - r) / h
        h_mat = j_mat.T @ j_mat + lam * np.eye(m)
        try:
            dx = np.linalg.solve(h_mat, -j_mat.T @ r)
        except np.linalg.LinAlgError:
            lam *= 10
            continue
        xn = x + dx
        ld, lc = unpack(xn)
        if (np.any(ld < 0.5e-3) or np.any(ld > 0.95 * g.a)
                or np.any(lc < 1e-3) or np.any(lc > 60e-3)):
            lam *= 10
            continue
        rn = residu(xn)
        cn = float(rn @ rn)
        if cn < cost:
            x, lam = xn, max(lam * 0.3, 1e-10)
            if np.linalg.norm(dx) < 1e-9:
                break
        else:
            lam *= 5.0
    ld, lc = unpack(x)
    meilleur = FiltreIrisCavites(ld, lc, filtre.guide, filtre.sigma, filtre.er, filtre.tan_delta)
    return meilleur, {"cout": float(residu(x) @ residu(x)), "historique": hist, "iterations": len(hist)}


def conception_initiale(n: int, f0: float, bw: float, cdc: CahierDesCharges,
                        guide: GuideRectangulaire = GUIDE_WR90,
                        sigma: float | None = None,
                        optimiser: bool = False) -> FiltreIrisCavites:
    """Dimensionnement analytique initial par la méthode des inverseurs de Cohn.

    On calcule les inverseurs J_i du prototype de Chebyshev pour la bande à
    -3 dB, puis les susceptances d'iris s_i = 1/J_i - J_i (relation exacte de
    l'inverseur à iris shunt) et les longueurs de cavité
        theta_i = pi - arctan(2/s_i)  (moyenne des deux iris voisins).
    Le raffinement par `optimiser_iris` compense ensuite la dispersion en
    longueur d'onde guidée des iris.
    """
    syn = parametres_inverseurs(n, f0, bw, cdc.ripple_db)
    s = syn["s_at_f0"]
    theta = syn["theta_at_f0"]
    largeurs = guide.largeur_iris(s, f0)
    beta0 = float(np.imag(guide.constante_propagation(f0)))
    # theta_j = pi - arctan(2/s_j) est la longueur électrique de l'inverseur ;
    # la cavité i vérifie beta0*L_i = (theta_i + theta_{i+1})/2.
    longueurs = 0.5 * (theta[:-1] + theta[1:]) / beta0
    init = FiltreIrisCavites(largeurs, longueurs, guide, sigma)
    if optimiser:
        init, _ = optimiser_iris(init, cdc, iterations=150)
    return init
