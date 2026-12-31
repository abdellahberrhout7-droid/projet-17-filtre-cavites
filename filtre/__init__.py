"""Projet 17 — Filtre passe-bande à cavités résonantes (WR-90, 10 GHz).

Modules :
    physique         : guides WR, mode TE10, iris inductifs, champs TE101
    prototype        : prototype de Chebyshev exact, résonateurs couplés, ABCD/S
    modele_physique  : cascade physique iris + cavités, métriques CDC, optimisation
    optimisation     : études paramétriques et recherche du dimensionnement optimal
"""

from .physique import (GuideRectangulaire, GUIDE_WR90, WR_GUIDES,
                       C0, MU0, EPS0, ETA0, SIGMA_CU)
from .prototype import (PrototypeChebyshev, CouplagesResonateurs,
                        abcd_to_s, cascade)
from .modele_physique import (CahierDesCharges, FiltreIrisCavites,
                              conception_initiale, optimiser_iris,
                              evaluer_cdc, cible_chebyshev, cible_cohn,
                              parametres_inverseurs)
from .optimisation import (etude_nombre_cavites, etude_couplages,
                           optimiser_cahier_des_charges, grille_frequences,
                           simuler_couples)

__all__ = [
    "GuideRectangulaire", "GUIDE_WR90", "WR_GUIDES",
    "C0", "MU0", "EPS0", "ETA0", "SIGMA_CU",
    "PrototypeChebyshev", "CouplagesResonateurs", "abcd_to_s", "cascade",
    "CahierDesCharges", "FiltreIrisCavites", "conception_initiale",
    "optimiser_iris", "evaluer_cdc", "cible_chebyshev", "cible_cohn",
    "parametres_inverseurs",
    "etude_nombre_cavites", "etude_couplages",
    "optimiser_cahier_des_charges", "grille_frequences", "simuler_couples",
]
