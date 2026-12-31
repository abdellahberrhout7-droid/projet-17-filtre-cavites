# Projet 17 — Filtre passe-bande à cavités résonantes (WR-90, 10 GHz)

**ENSAT · Filière GSR** — Réalisé par : **El Bakkouri Achraf**, **Bourahou Mohammed**, **Berrhout Abdellah**

Réalisation complète du Projet 17 du guide « MINI-projets (guide d'onde) », réparti en **3 membres**
autour d'un même projet cohérent : étude théorique, modélisation Python, application Web interactive,
rapport scientifique et présentation orale.

## Cahier des charges

| Critère | Objectif | Circuit équivalent (optimal) | Iris + cavités (cuivre) |
|---|---|---|---|
| Fréquence centrale (−3 dB) | 10 GHz | 10,004 GHz | 10,010 GHz |
| Bande passante à −3 dB | 500 MHz | 496 MHz | 516 MHz |
| Pertes d'insertion (bande utile) | < 1 dB | 0,457 dB | 0,769 dB |
| Réjection à 9 GHz | > 30 dB | 73,8 dB | 73,7 dB |
| Réjection à 11 GHz | > 30 dB | 69,4 dB | 57,1 dB |
| Conformité | — | ✅ | ✅ |

La bande utile est définie hors points à −3 dB : `[f₀ − 0,45·BW, f₀ + 0,45·BW] = [9,775 ; 10,225] GHz`.

## Répartition du travail (groupe de 3)

- **El Bakkouri Achraf — Étude théorique et rapport** : propagation TE₁₀ du guide rectangulaire, fréquences de
  coupure, constante de propagation, impédance modale, pertes de Collin, cavité TE₁₀₁, iris inductif,
  synthèse de Chebyshev, paramètres S, hypothèses et limites de validité ; rédaction du rapport et de
  la présentation.
- **Bourahou Mohammed — Modélisation Python et optimisation** : package `filtre/`, deux modèles complémentaires
  (résonateurs couplés + cascade physique iris/cavités), études paramétriques, optimisation du
  dimensionnement, exports CSV/JSON et figures.
- **Berrhout Abdellah — Application Web interactive** : `app.py` (Streamlit), curseurs et champs avec mise à
  jour automatique, 6 indicateurs, 5 onglets, boutons d'optimisation et de réinitialisation,
  intégration de la démonstration.

## Structure du projet

```
projet_17_filtre_cavites/
├── app.py                                   # Application Web Streamlit (Berrhout Abdellah)
├── filtre/                                  # Moteur numérique NumPy pur (Bourahou Mohammed)
│   ├── physique.py                          # WR, TE10 complexe, Collin, iris, champs TE101
│   ├── prototype.py                         # Chebyshev exact, ABCD ↔ S, résonateurs couplés
│   ├── modele_physique.py                   # Cascade iris + cavités, CDC, Cohn, LM
│   ├── optimisation.py                      # Études N/couplages, recherche optimale
│   └── __init__.py
├── scripts/
│   ├── simuler.py                           # Exports CSV/JSON + 8 figures PNG
│   ├── generer_livrables.py                 # Rapport PDF + présentation PPTX
│   └── generer_rapports_membres.py          # Rapport par membre (logo ENSAT)
├── resultats/                               # 9 CSV + synthese_optimale.json
├── figures/                                 # 8 figures scientifiques PNG
├── rapport/rapport_scientifique_projet17.pdf    # Rapport scientifique (9 pages)
├── rapport/rapport_par_membre.pdf               # Contribution détaillée par membre (9 pages)
└── presentation/presentation_projet17.pptx      # Présentation orale (12 diapositives)
```

## Lancement

```powershell
py -3 -m streamlit run app.py
```

Puis, pour régénérer l'ensemble des résultats et livrables :

```powershell
py -3 scripts/simuler.py
py -3 scripts/generer_livrables.py
py -3 scripts/generer_rapports_membres.py
```

Dépendances : `numpy`, `matplotlib`, `pandas`, `streamlit`, `reportlab`, `python-pptx`, `pypdf`, `Pillow`
(aucune dépendance à `scipy` ni `scikit-rf` : les optimisations sont implémentées en NumPy pur).

## Déploiement Streamlit

GitHub Pages ne peut pas exécuter une application Streamlit. Pour publier l'interface interactive
avec le même comportement que `http://localhost:8501`, utilisez Streamlit Community Cloud :

1. Ouvrez <https://share.streamlit.io/>.
2. Connectez-vous avec votre compte GitHub.
3. Cliquez sur **Create app**.
4. Sélectionnez le dépôt `abdellahberrhout7-droid/projet-17-filtre-cavites`,
   la branche `main` et le fichier principal `app.py`.
5. Cliquez sur **Deploy**.

Streamlit fournira ensuite une URL publique permanente pour l'application.

## Modèles et résultats clés

1. **Circuit à résonateurs couplés (synthèse exacte de Chebyshev)** — configuration retenue :
   `N = 5`, ondulation `0,05 dB`, `Q₀ = ∞`, `Δr = 0,04254`, `k = [0,03631 ; 0,02683 ; 0,02683 ; 0,03631]`,
   `Qe1 = QeN = 23,47`. Vérification de la ladder shunt à `~5·10⁻¹⁶` près.
2. **Cascade physique iris inductifs + cavités TE₁₀ (WR-90, cuivre σ = 5,8·10⁷ S/m)** :
   - ouvertures d'iris `dⱼ` (mm) : `9,197 / 5,713 / 5,165 / 5,299 / 6,632 / 11,500`
   - longueurs de cavité `Lᵢ` (mm) : `17,431 / 18,728 / 18,893 / 18,625 / 17,008`
   - réjection `-73,7 dB` (9 GHz) et `-57,1 dB` (11 GHz), `IL = 0,769 dB`, `RL = -8,8 dB`.

**Point physique essentiel** : la réactance normalisée d'un iris inductif varie comme `λg₀/λg`, de sorte
que la réponse du filtre réel est symétrique sur une échelle de longueur d'onde libre (`1/f`, loi de
Cohn 1957) et non sur une échelle de fréquence linéaire. L'initialisation analytique par inverseurs
(`sⱼ = 1/Jⱼ − Jⱼ`, `β₀Lᵢ = (θᵢ + θᵢ₊₁)/2` avec `θⱼ = π − arctan(2/sⱼ)`) suivie d'une optimisation
de Levenberg-Marquardt sur les `2N+1` dimensions physiques compense cette dispersion et permet de
satisfaire le cahier des charges avec les pertes du cuivre.

**Valeurs de référence WR-90 / TE₁₀ à 10 GHz** : `a = 22,86 mm`, `b = 10,16 mm`,
`fc10 = 6,557 GHz` (monomode), `λg = 39,71 mm`, `β = 158,2 rad/m`, `Z_TE = 499,0 Ω`,
`α_c(Cu) = 0,217 dB/m`.

## Hypothèses et limites

- Air (`εᵣ = 1`), parois parfaitement conductrices en première approche ; pertes conductrices
  (formule de Collin) et diélectriques ajoutées en second temps via `γ = α + jβ`.
- Iris minces (`t ≪ λg`) modélisés par une admittance shunt `Y = −j s Y₀` ; cavité assimilée à une
  section de ligne TE₁₀.
- Modes évanescents d'ordre supérieur au voisinage des iris, épaisseur finie, chanfreins et vis
  d'accord non modélisés : une validation par solveur 3D (HFSS/CST) reste nécessaire avant fabrication.

## Références

- S. B. Cohn, *Direct-Coupled-Resonator Filters*, Proc. IRE 45(2), 187–196, 1957.
- R. E. Collin, *Foundations for Microwave Engineering*, 2e éd., IEEE Press, 2001.
- D. M. Pozar, *Microwave Engineering*, 4e éd., Wiley, 2012.
- G. L. Matthaei, L. Young, E. M. T. Jones, *Microwave Filters, Impedance-Matching Networks and
  Coupling Structures*, Artech House, 1980.

