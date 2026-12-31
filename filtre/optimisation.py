"""Études paramétriques et optimisation au cahier des charges (Projet 17).

Deux niveaux de modélisation complémentaires sont utilisés :
    1. Modèle à résonateurs couplés (circuit équivalent exact de Chebyshev) :
       sert au dimensionnement optimal (N, ondulation, couplages k_ij, Qe, Q0) ;
    2. Modèle physique iris + cavités (lignes TE10 + admittances d'iris) :
       traduit le dimensionnement en ouvertures d'iris et longueurs de cavité.
"""

from __future__ import annotations

import numpy as np

from .modele_physique import CahierDesCharges, evaluer_cdc
from .prototype import CouplagesResonateurs


def grille_frequences(cdc: CahierDesCharges, fmin: float | None = None,
                      fmax: float | None = None, n: int = 601) -> np.ndarray:
    """Grille de fréquences régulière, incluant exactement 9, 10 et 11 GHz."""
    lo = cdc.f0 - 1.5 * cdc.bw if fmin is None else fmin
    hi = cdc.f0 + 1.5 * cdc.bw if fmax is None else fmax
    return np.unique(np.concatenate([np.linspace(lo, hi, n),
                                     [cdc.f_rej[0], cdc.f0, cdc.f_rej[1],
                                      cdc.f0 - cdc.bw / 2, cdc.f0 + cdc.bw / 2]]))


def simuler_couples(cdc: CahierDesCharges, n: int, ripple_db: float,
                    q0: float = 2000.0, f: np.ndarray | None = None,
                    couplages: np.ndarray | None = None,
                    qe: tuple[float, float] | None = None,
                    detuning: np.ndarray | None = None) -> dict:
    """Réponse du circuit à N résonateurs couplés et métriques du cahier des charges."""
    f = grille_frequences(cdc) if f is None else np.asarray(f, dtype=float)
    cpl = CouplagesResonateurs.from_specs(cdc.f0, cdc.bw, n, ripple_db)
    s11, s21 = cpl.reponse(f, q0=q0, couplages=couplages, qe=qe, detuning=detuning)
    res = {
        "f": f, "s11": s11, "s21": s21,
        "s11_db": 20.0 * np.log10(np.maximum(np.abs(s11), 1e-12)),
        "s21_db": 20.0 * np.log10(np.maximum(np.abs(s21), 1e-12)),
        "couplages": cpl,
    }
    res["cdc"] = evaluer_cdc(res, cdc)
    return res


def _cost_cdc(cdc: CahierDesCharges, metrics: dict) -> float:
    """Fonction de coût pénalisant tout écart au cahier des charges avec marge."""
    f3, bw = metrics["f_3db"], metrics["bw_3db"]
    il = metrics["il_max_db"]
    r9, r11 = metrics["rejection_db"][cdc.f_rej[0]], metrics["rejection_db"][cdc.f_rej[1]]
    if not (np.isfinite(f3) and np.isfinite(bw)):
        return 1e6
    c = ((f3 - cdc.f0) / (0.02 * cdc.bw)) ** 2 * 10          # f0 à ±2 % de BW
    c += ((bw - cdc.bw) / (0.03 * cdc.bw)) ** 2 * 10         # BW à ±3 %
    c += max(0.0, il - 0.70 * cdc.il_max_db) ** 2 * 200      # IL < 0.7 dB (marge)
    c += sum(max(0.0, r + cdc.rej_min_db + 3.0) ** 2 * 2
             for r in (r9, r11))                              # réjection > 33 dB
    return float(c)


def etude_nombre_cavites(cdc: CahierDesCharges, ns=(2, 3, 4, 5, 6),
                         ripple_db: float = 0.1, q0: float = 2000.0) -> list[dict]:
    """Influence du nombre de cavités N sur les performances (cahier des charges)."""
    f = grille_frequences(cdc)
    out = []
    for n in ns:
        r = simuler_couples(cdc, n, ripple_db, q0, f)
        m = r["cdc"]
        out.append({
            "N": n, "k_min": float(r["couplages"].k.min()),
            "k_max": float(r["couplages"].k.max()),
            "Qe": r["couplages"].qe1,
            "f_3db_GHz": m["f_3db"] / 1e9, "BW_MHz": m["bw_3db"] / 1e6,
            "IL_max_dB": m["il_max_db"], "RL_min_dB": m["rl_min_db"],
            "rej_9GHz_dB": m["rejection_db"][cdc.f_rej[0]],
            "rej_11GHz_dB": m["rejection_db"][cdc.f_rej[1]],
            "conforme": m["conforme"], "cout": _cost_cdc(cdc, m),
        })
    return out


def etude_couplages(cdc: CahierDesCharges, n: int = 4, ripple_db: float = 0.1,
                    q0: float = 2000.0,
                    facteurs=(0.80, 0.90, 1.00, 1.10, 1.20)) -> list[dict]:
    """Sensibilité de la réponse à une mise à l'échelle globale des couplages k_ij."""
    f = grille_frequences(cdc)
    cpl = CouplagesResonateurs.from_specs(cdc.f0, cdc.bw, n, ripple_db)
    out = []
    for alpha in facteurs:
        r = simuler_couples(cdc, n, ripple_db, q0, f, couplages=alpha * cpl.k)
        m = r["cdc"]
        out.append({
            "facteur_k": alpha, "f_3db_GHz": m["f_3db"] / 1e9,
            "BW_MHz": m["bw_3db"] / 1e6, "IL_max_dB": m["il_max_db"],
            "RL_min_dB": m["rl_min_db"],
            "rej_9GHz_dB": m["rejection_db"][cdc.f_rej[0]],
            "rej_11GHz_dB": m["rejection_db"][cdc.f_rej[1]],
            "conforme": m["conforme"],
        })
    return out


def optimiser_cahier_des_charges(cdc: CahierDesCharges,
                                 ns=(3, 4, 5),
                                 ripples=(0.05, 0.10, 0.15, 0.20),
                                 q0s=(1000.0, 1500.0, 2000.0, 3000.0, 5000.0, np.inf)) -> dict:
    """Recherche du meilleur compromis (N, ondulation, Q0) au cahier des charges.

    Le facteur de qualité non chargé Q0 résume les pertes conductrices et
    diélectriques ; le modèle minimise un coût quadratique avec marge sur
    f0, BW, pertes d'insertion et réjection à 9/11 GHz.
    """
    f = grille_frequences(cdc)
    lignes = []
    for n in ns:
        for rip in ripples:
            for q0 in q0s:
                r = simuler_couples(cdc, n, rip, q0, f)
                m = r["cdc"]
                lignes.append({
                    "N": n, "ripple_dB": rip, "Q0": q0,
                    "f_3db_GHz": m["f_3db"] / 1e9, "BW_MHz": m["bw_3db"] / 1e6,
                    "IL_max_dB": m["il_max_db"], "RL_min_dB": m["rl_min_db"],
                    "rej_9GHz_dB": m["rejection_db"][cdc.f_rej[0]],
                    "rej_11GHz_dB": m["rejection_db"][cdc.f_rej[1]],
                    "conforme": m["conforme"], "cout": _cost_cdc(cdc, m),
                })
    meilleur = min(lignes, key=lambda d: d["cout"])
    return {
        "meilleur": meilleur,
        "tableau": lignes,
        "response": simuler_couples(cdc, meilleur["N"], meilleur["ripple_dB"],
                                    meilleur["Q0"], f),
    }
