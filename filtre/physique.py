"""Physique des guides d'ondes rectangulaires et des iris inductifs.

Projet 17 — Filtre passe-bande à cavités résonantes (filière GSR).
Hypothèses de départ : guide rempli d'air, parois parfaitement conductrices
(pertes conductrices et diélectriques introduites en second temps).

Conventions :
    - dependance temporelle e^(j w t) ;
    - mode fondamental TE10 propagé selon z ;
    - grandeur complexe gamma = alpha + j beta.
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

# Constantes physiques (SI)
C0 = 299_792_458.0
MU0 = 4.0 * np.pi * 1e-7
EPS0 = 8.8541878128e-12
ETA0 = np.sqrt(MU0 / EPS0)          # ~376.73 ohm
SIGMA_CU = 5.8e7                    # conductivité du cuivre (S/m)

# Tableau commun du guide de mini-projets (section 4)
WR_GUIDES: dict[str, dict] = {
    "WR-137": {"a": 34.85e-3, "b": 15.80e-3, "bande": (5.85, 8.20)},
    "WR-112": {"a": 28.50e-3, "b": 12.62e-3, "bande": (7.05, 10.00)},
    "WR-90":  {"a": 22.86e-3, "b": 10.16e-3, "bande": (8.20, 12.40)},
    "WR-75":  {"a": 19.05e-3, "b": 9.525e-3, "bande": (10.00, 15.00)},
    "WR-62":  {"a": 15.80e-3, "b": 7.90e-3,  "bande": (12.40, 18.00)},
    "WR-42":  {"a": 10.668e-3, "b": 4.318e-3, "bande": (18.00, 26.50)},
}


@dataclass(frozen=True)
class GuideRectangulaire:
    """Guide rectangulaire a x b (a > b), axe de propagation z."""

    nom: str = "WR-90"
    a: float = 22.86e-3
    b: float = 10.16e-3
    bande: tuple[float, float] = (8.20, 12.40)

    @classmethod
    def depuis_catalogue(cls, nom: str) -> "GuideRectangulaire":
        d = WR_GUIDES[nom]
        return cls(nom=nom, a=d["a"], b=d["b"], bande=d["bande"])

    # ------------------------------------------------------------------
    # Modes et propagation
    # ------------------------------------------------------------------
    def fc_te(self, m: int, n: int, er: float = 1.0) -> float:
        """Fréquence de coupure du mode TEmn (Hz), diélectrique non magnétique."""
        return C0 / (2.0 * np.sqrt(er)) * np.hypot(m / self.a, n / self.b)

    def modes_propagees(self, f: float, er: float = 1.0, nmax: int = 6) -> list[tuple[int, int, float]]:
        """Liste (m, n, fc) des modes TE propageables à la fréquence f."""
        out = []
        for m in range(1, nmax + 1):
            for n in range(0, nmax + 1):
                if m == 0 and n == 0:
                    continue
                fc = self.fc_te(m, n, er)
                if fc < f:
                    out.append((m, n, fc))
        return sorted(out, key=lambda t: t[2])

    def constante_propagation(self, f: float | np.ndarray, er: float = 1.0,
                              tan_delta: float = 0.0) -> np.ndarray:
        """gamma = sqrt(kc^2 - k0^2 er (1 - j tan_delta)) pour le mode TE10."""
        f = np.asarray(f, dtype=float)
        k0 = 2.0 * np.pi * f / C0
        kc = np.pi / self.a
        return np.sqrt(kc**2 - k0**2 * er * (1.0 - 1j * tan_delta) + 0j)

    def alpha_conducteur(self, f: float | np.ndarray, er: float = 1.0,
                         sigma: float = SIGMA_CU) -> np.ndarray:
        """Affaiblissement conducteur du mode TE10 (Np/m), formule de Collin."""
        f = np.asarray(f, dtype=float)
        fc = self.fc_te(1, 0, er)
        ratio = np.clip(fc / f, 0.0, 0.999999)
        rs = np.sqrt(np.pi * f * MU0 / sigma)
        eta = ETA0 / np.sqrt(er)
        return (2.0 * rs / (self.b * eta * np.sqrt(1.0 - ratio**2))
                * (1.0 + (2.0 * self.b / self.a) * ratio**2))

    def parametres(self, f: float | np.ndarray, er: float = 1.0,
                   tan_delta: float = 0.0, sigma: float | None = None) -> dict[str, np.ndarray]:
        """Paramètres complets du mode TE10 à la fréquence f.

        sigma=None -> parois parfaitement conductrices (alpha_c = 0).
        """
        f = np.asarray(f, dtype=float)
        gamma = self.constante_propagation(f, er, tan_delta)
        alpha_d = np.real(gamma)
        alpha_c = np.zeros_like(f) if sigma is None else self.alpha_conducteur(f, er, sigma)
        alpha = alpha_d + alpha_c
        beta = np.imag(gamma)
        z_te = 1j * 2.0 * np.pi * f * MU0 / gamma
        fc = self.fc_te(1, 0, er)
        with np.errstate(divide="ignore", invalid="ignore"):
            lambda_g = np.where(beta > 0, 2.0 * np.pi / beta, np.inf)
            v_g = np.where(beta > 0, 2.0 * np.pi * f / beta, np.inf)
        return {
            "f": f, "fc": fc, "gamma": gamma, "alpha": alpha, "alpha_c": alpha_c,
            "alpha_d": alpha_d, "beta": beta, "lambda_g": lambda_g,
            "z_te": z_te, "v_g": v_g,
        }

    # ------------------------------------------------------------------
    # Iris inductif mince (equivalent shunt)
    # ------------------------------------------------------------------
    def susceptance_iris(self, d: float | np.ndarray, f: float | np.ndarray,
                         er: float = 1.0) -> np.ndarray:
        """Susceptance normalisee |B|/Y0 d'un iris inductif d'ouverture d.

        Formule classique de Collin (iris mince, mode TE10 dominant) :
            |B|/Y0 = (lambda_g / a) * cot^2(pi d / (2 a))
        """
        f = np.asarray(f, dtype=float)
        d = np.asarray(d, dtype=float)
        if np.any(d <= 0) or np.any(d >= self.a):
            raise ValueError("L'ouverture de l'iris doit vérifier 0 < d < a")
        lg = 2.0 * np.pi / np.imag(self.constante_propagation(f, er))
        return (lg / self.a) / np.tan(np.pi * d / (2.0 * self.a)) ** 2

    def largeur_iris(self, s: float | np.ndarray, f: float | np.ndarray,
                     er: float = 1.0) -> np.ndarray:
        """Inversion de la formule de Collin : ouverture d en fonction de s=|B|/Y0."""
        f = np.asarray(f, dtype=float)
        s = np.asarray(s, dtype=float)
        if np.any(s <= 0):
            raise ValueError("La susceptance normalisée s doit être strictement positive")
        lg = 2.0 * np.pi / np.imag(self.constante_propagation(f, er))
        return 2.0 * self.a / np.pi * np.arctan(np.sqrt(lg / (self.a * s)))

    def longueur_cavite_cohn(self, s: float, f0: float, er: float = 1.0) -> float:
        """Longueur de résonance TE101 d'une cavité entre deux iris identiques s.

        Condition d'inverseur de Cohn : tan(theta/2) = (s + sqrt(s^2+4))/2,
        avec theta = beta(f0) * L  (cavite entre deux demi-cavités / iris).
        """
        t = (s + np.sqrt(s**2 + 4.0)) / 2.0
        theta = 2.0 * np.arctan(t)
        beta0 = float(np.imag(self.constante_propagation(f0, er)))
        return theta / beta0

    # ------------------------------------------------------------------
    # Distributions de champs (visualisation pédagogique)
    # ------------------------------------------------------------------
    def champs_te10(self, x: np.ndarray, z: np.ndarray, f: float,
                    e0: float = 1.0, phase: float = 0.0) -> dict[str, np.ndarray]:
        """Champs du mode TE10 dans le guide (coupe x-z, y invariant)."""
        p = self.parametres(f)
        beta = float(p["beta"])
        omega = 2.0 * np.pi * f
        sin_x = np.sin(np.pi * x / self.a)
        cos_x = np.cos(np.pi * x / self.a)
        prop = np.exp(-1j * (beta * z - phase))
        ey = e0 * sin_x * prop
        hx = -beta / (omega * MU0) * ey
        hz = 1j * np.pi / (omega * MU0 * self.a) * e0 * cos_x * prop
        return {"Ey": ey, "Hx": hx, "Hz": hz}

    def champs_te101(self, x: np.ndarray, z: np.ndarray, L: float,
                     e0: float = 1.0, phase: float = 0.0) -> dict[str, np.ndarray]:
        """Champs du mode résonant TE101 dans une cavité de longueur L (0<z<L)."""
        omega_0 = 2.0 * np.pi * C0 / (2.0 * self.a)
        sx = np.sin(np.pi * x / self.a)
        cx = np.cos(np.pi * x / self.a)
        sz = np.sin(np.pi * z / L)
        cz = np.cos(np.pi * z / L)
        t = np.exp(1j * phase)
        ey = e0 * sx * sz * t
        hx = -1j * np.pi / (omega_0 * MU0 * L) * e0 * sx * cz * t
        hz = 1j * np.pi / (omega_0 * MU0 * self.a) * e0 * cx * sz * t
        return {"Ey": ey, "Hx": hx, "Hz": hz}


GUIDE_WR90 = GuideRectangulaire.depuis_catalogue("WR-90")
