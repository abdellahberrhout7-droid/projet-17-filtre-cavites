"""Synthèse du prototype de Chebyshev et modèle à résonateurs couplés.

Le filtre à N cavités couplées est ramené au prototype passe-bas normalisé
(éléments g_i, conductances de source/charge g0=1, g_{N+1}=GL), puis au
circuit équivalent à N résonateurs parallèles (pente de susceptance b_i)
reliés par des inverseurs d'admittance J (coefficients de couplage k_ij,
facteurs de qualité externes Qe).

Références :
    - Matthaei, Young & Jones, Microwave Filters, Impedance-Matching Networks
      and Coupling Structures (1964) ;
    - Pozar, Microwave Engineering, ch. 8 ;
    - Cameron, Kudsia & Mansour, Microwave Filters for Communication Systems.
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np


# ---------------------------------------------------------------------------
# Matrices ABCD et paramètres S
# ---------------------------------------------------------------------------
def abcd_shunt(y: np.ndarray | complex) -> np.ndarray:
    """Admittance shunt Y : [[1, 0], [Y, 1]] (Y peut être un tableau)."""
    y = np.asarray(y, dtype=complex)
    out = np.zeros(y.shape + (2, 2), dtype=complex)
    out[..., 0, 0] = 1.0
    out[..., 1, 1] = 1.0
    out[..., 1, 0] = y
    return out


def abcd_serie(z: np.ndarray | complex) -> np.ndarray:
    """Impédance série Z : [[1, Z], [0, 1]]."""
    z = np.asarray(z, dtype=complex)
    out = np.zeros(z.shape + (2, 2), dtype=complex)
    out[..., 0, 0] = 1.0
    out[..., 1, 1] = 1.0
    out[..., 0, 1] = z
    return out


def abcd_line(theta: np.ndarray | complex, z0: np.ndarray | complex,
              alpha_l: np.ndarray | complex = 0.0) -> np.ndarray:
    """Section de ligne de longueur électrique theta, impédance Z0, pertes alpha_l (Np)."""
    th = theta + 1j * np.asarray(alpha_l)
    c, s = np.cos(th), np.sin(th)
    z0 = np.asarray(z0, dtype=complex)
    out = np.empty(np.broadcast(th, z0).shape + (2, 2), dtype=complex)
    out[..., 0, 0] = c
    out[..., 1, 1] = c
    out[..., 0, 1] = 1j * z0 * s
    out[..., 1, 0] = 1j * s / z0
    return out


def abcd_inverter_j(jn: float, z0: np.ndarray | complex) -> np.ndarray:
    """Inverseur d'admittance normalisé J_n = J/Y0 : [[0, j Z0/J_n], [j J_n/Z0, 0]]."""
    z0 = np.asarray(z0, dtype=complex)
    out = np.zeros(z0.shape + (2, 2), dtype=complex)
    out[..., 0, 1] = 1j * z0 / jn
    out[..., 1, 0] = 1j * jn / z0
    return out


def abcd_to_s(m: np.ndarray, z1: np.ndarray | float, z2: np.ndarray | float | None = None):
    """Conversion ABCD -> (S11, S21) pour terminaisons réelles R1, R2.

    Convention [V1, I1]^T = M [V2, -I2]^T.
    """
    r1 = np.asarray(z1, dtype=float)
    r2 = r1 if z2 is None else np.asarray(z2, dtype=float)
    a, b, c, d = m[..., 0, 0], m[..., 0, 1], m[..., 1, 0], m[..., 1, 1]
    den = a * r2 + b + c * r1 * r2 + d * r1
    s11 = (a * r2 + b - c * r1 * r2 - d * r1) / den
    s21 = 2.0 * np.sqrt(r1 * r2) / den
    return s11, s21


def cascade(*matrices: np.ndarray) -> np.ndarray:
    """Produit d'une suite de matrices ABCD (formes (...,2,2))."""
    out = None
    for mat in matrices:
        out = mat if out is None else out @ mat
    return out


# ---------------------------------------------------------------------------
# Prototype passe-bas de Chebyshev (formules exactes)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PrototypeChebyshev:
    """Éléments normalisés du prototype passe-bas de Chebyshev."""

    n: int
    ripple_db: float
    g: np.ndarray          # g_1 ... g_N
    gl: float              # conductance de charge g_{N+1}
    epsilon: float         # paramètre d'ondulation

    @classmethod
    def from_specs(cls, n: int, ripple_db: float) -> "PrototypeChebyshev":
        if n < 1:
            raise ValueError("Le nombre de cavités N doit être >= 1")
        if ripple_db <= 0:
            raise ValueError("L'ondulation doit être strictement positive (dB)")
        eps = np.sqrt(10.0 ** (ripple_db / 10.0) - 1.0)
        beta = 2.0 * np.arcsinh(1.0 / eps)
        gam = np.sinh(beta / (2.0 * n))
        a = np.sin((2.0 * np.arange(1, n + 1) - 1.0) * np.pi / (2.0 * n))
        b = gam**2 + np.sin(np.arange(1, n + 1) * np.pi / n) ** 2
        g = [2.0 * a[0] / gam]
        for k in range(1, n):
            g.append(4.0 * a[k - 1] * a[k] / (g[k - 1] * b[k - 1]))
        gl = 1.0 if n % 2 == 1 else 1.0 / np.tanh(beta / 4.0) ** 2
        return cls(n, ripple_db, np.array(g), gl, eps)

    def reponse_passe_bas(self, omega: np.ndarray) -> np.ndarray:
        """|S21(j Omega)| du prototype passe-bas (topologie alternée)."""
        omega = np.asarray(omega, dtype=float)
        series_first = (self.n % 2 == 0)
        mats = []
        for i, gi in enumerate(self.g):
            is_series = (i % 2 == 1) if series_first else (i % 2 == 0)
            mats.append(abcd_serie(1j * omega * gi) if is_series
                        else abcd_shunt(1j * omega * gi))
        _, s21 = abcd_to_s(cascade(*mats), 1.0, 1.0 / self.gl)
        return np.abs(s21)

    def reponse_chebyshev_analytique(self, omega: np.ndarray) -> np.ndarray:
        """Formule fermée 1/sqrt(1 + eps^2 T_N^2(Omega))."""
        omega = np.asarray(omega, dtype=float)
        x = np.clip(omega, -1.0, 1.0)
        tn = np.where(np.abs(omega) <= 1.0,
                      np.cos(self.n * np.arccos(x)),
                      np.cosh(self.n * np.arccosh(np.maximum(np.abs(omega), 1.0))))
        return 1.0 / np.sqrt(1.0 + self.epsilon**2 * tn**2)


@dataclass(frozen=True)
class CouplagesResonateurs:
    """Paramètres du circuit à résonateurs couplés (circuit équivalent du filtre)."""

    f0: float
    delta: float                 # largeur de bande relative = BW / f0
    prototype: PrototypeChebyshev
    b_slope: np.ndarray          # pentes de susceptance normalisées b_i = g_i / Delta
    k: np.ndarray                # coefficients de couplage inter-cavités k_{i,i+1}
    qe1: float                   # facteur de qualité externe entrée
    qen: float                   # facteur de qualité externe sortie

    @classmethod
    def from_specs(cls, f0: float, bw: float, n: int, ripple_db: float,
                   bande_3db: bool = True) -> "CouplagesResonateurs":
        """Synthèse pour une bande passante `bw`.

        Si bande_3db=True (défaut), `bw` est la bande à -3 dB du cahier des
        charges : la bande d'ondulation du prototype de Chebyshev est alors
        delta_ripple = (bw/f0) / Omega_3dB avec
            Omega_3dB = cosh( arccosh(1/eps) / N ),
        solution de eps * T_N(Omega) = 1.
        """
        proto = PrototypeChebyshev.from_specs(n, ripple_db)
        delta = bw / f0
        if bande_3db:
            omega_3db = np.cosh(np.arccosh(1.0 / proto.epsilon) / n)
            delta = delta / omega_3db
        b = proto.g / delta
        k = delta / np.sqrt(proto.g[:-1] * proto.g[1:])   # k_{i,i+1}
        qe1 = b[0]                                         # = g1 / Delta
        qen = b[-1] * proto.gl                             # = gN*g_{N+1} / Delta
        return cls(f0, delta, proto, b, k, qe1, qen)

    def reponse(self, f: np.ndarray, q0: float = np.inf,
                couplages: np.ndarray | None = None,
                qe: tuple[float, float] | None = None,
                detuning: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Calcule (S11, S21) du circuit à N résonateurs shunt + inverseurs J.

        Par défaut, les inverseurs sont ceux de la synthèse de Chebyshev :
            J_{01} = sqrt(b1/Qe1),  J_{i,i+1} = sqrt(k_ij sqrt(b_i b_{i+1})),
            J_{N,N+1} = sqrt(bN/QeN).
        L'utilisateur peut surcharger `couplages` (k_ij) et `qe` pour une
        étude paramétrique, ou `detuning` (désaccords normalises en Δf/f0).
        """
        f = np.asarray(f, dtype=float)
        n = len(self.b_slope)
        k = self.k if couplages is None else np.asarray(couplages, dtype=float)
        qe1, qen = (self.qe1, self.qen) if qe is None else qe
        if len(k) != n - 1:
            raise ValueError(f"Il faut {n-1} coefficients de couplage")
        delta_f = (0.0 if detuning is None else np.asarray(detuning, dtype=float))
        # Admittance du résonateur parallèle i (normalisée à Y0)
        x = f / self.f0 - self.f0 / f
        y_res = np.empty((n,) + f.shape, dtype=complex)
        for i in range(n):
            b = self.b_slope[i]
            d = x - (delta_f[i] if np.ndim(delta_f) > 0 else 0.0)
            g0 = b / q0 if np.isfinite(q0) and q0 > 0 else 0.0
            y_res[i] = g0 + 1j * b * d
        # Inverseurs
        j01 = np.sqrt(self.b_slope[0] / qe1)
        j_in = np.empty(n + 1)
        j_in[0] = j01
        for i in range(n - 1):
            j_in[i + 1] = np.sqrt(k[i] * np.sqrt(self.b_slope[i] * self.b_slope[i + 1]))
        j_in[n] = np.sqrt(self.b_slope[-1] / qen)
        # Cascade : Inv0 - Res1 - Inv1 - ... - ResN - InvN
        mats = []
        for i in range(n):
            mats.append(abcd_inverter_j(j_in[i], 1.0))
            mats.append(abcd_shunt(y_res[i]))
        mats.append(abcd_inverter_j(j_in[n], 1.0))
        return abcd_to_s(cascade(*mats), 1.0, 1.0)
