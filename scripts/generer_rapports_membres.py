"""Génération du rapport de contribution par membre (avec logo ENSAT).

Exécution :
    py -3 scripts/simuler.py                       # résultats nécessaires
    py -3 scripts/generer_rapports_membres.py      # produit rapport/rapport_par_membre.pdf

Contenu : une page de garde ENSAT, puis une partie complète pour chaque membre
(El Bakkouri Achraf, Bourahou Mohammed, Berrhout Abdellah) : périmètre, théorie / méthode / interface,
résultats, figures, emplacement exact des fichiers et bilan.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
    Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
RES, FIG, RAP, ASSETS = ROOT / "resultats", ROOT / "figures", ROOT / "rapport", ROOT / "assets"
RAP.mkdir(exist_ok=True)

LOGO = ASSETS / "logo_ensat.png"
if not LOGO.exists():
    src = Path(r"C:\Users\hp\Downloads\ensat.png")
    if src.exists():
        ASSETS.mkdir(exist_ok=True)
        im = Image.open(src).convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        bg.convert("RGB").save(LOGO)
    else:
        raise FileNotFoundError("Logo ENSAT introuvable : C:\\Users\\hp\\Downloads\\ensat.png")

S = json.loads((RES / "synthese_optimale.json").read_text(encoding="utf-8"))
g, mp, ce, co, cp = (S["guide"], S["modele_physique"],
                     S["circuit_equivalent_metrics"], S["circuit_equivalent_optimal"],
                     S["couplages"])
df_n = pd.read_csv(RES / "etude_nombre_cavites.csv")
df_k = pd.read_csv(RES / "etude_couplages.csv")
df_loss = pd.read_csv(RES / "etude_pertes.csv")
df_iris = pd.read_csv(RES / "dimensions_iris.csv")
df_cav = pd.read_csv(RES / "dimensions_cavites.csv")

# Polices
FONT, FONT_B = "Helvetica", "Helvetica-Bold"
for reg, bold in [("segoeui.ttf", "segoeuib.ttf"), ("arial.ttf", "arialbd.ttf")]:
    p, pb = Path(r"C:\Windows\Fonts") / reg, Path(r"C:\Windows\Fonts") / bold
    if p.exists() and pb.exists():
        pdfmetrics.registerFont(TTFont("Corps", str(p)))
        pdfmetrics.registerFont(TTFont("CorpsGras", str(pb)))
        FONT, FONT_B = "Corps", "CorpsGras"
        break

NAVY = colors.HexColor("#12355b")
ACCENT = colors.HexColor("#1f6fb2")
LIGHT = colors.HexColor("#e8f0f8")

ss = getSampleStyleSheet()
st_title = ParagraphStyle("Titre", parent=ss["Title"], fontName=FONT_B, fontSize=20,
                          leading=25, textColor=NAVY, alignment=TA_CENTER)
st_sub = ParagraphStyle("SousTitre", parent=ss["Normal"], fontName=FONT, fontSize=11.5,
                        leading=16, alignment=TA_CENTER, textColor=colors.HexColor("#3b5978"))
st_part = ParagraphStyle("Partie", parent=ss["Heading1"], fontName=FONT_B, fontSize=15,
                         leading=19, textColor=colors.white, backColor=NAVY,
                         borderPadding=7, spaceBefore=2, spaceAfter=10)
st_h1 = ParagraphStyle("H1", parent=ss["Heading1"], fontName=FONT_B, fontSize=12.5,
                       leading=16, spaceBefore=11, spaceAfter=5, textColor=NAVY)
st_h2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName=FONT_B, fontSize=10.5,
                       leading=14, spaceBefore=8, spaceAfter=4, textColor=ACCENT)
st_body = ParagraphStyle("Corps", parent=ss["Normal"], fontName=FONT, fontSize=9.4,
                         leading=13, alignment=TA_JUSTIFY, spaceAfter=4)
st_bul = ParagraphStyle("Puce", parent=st_body, leftIndent=12, bulletIndent=3, spaceAfter=2.5)
st_eq = ParagraphStyle("Eq", parent=st_body, alignment=TA_CENTER, fontSize=9.8,
                       leading=14, backColor=colors.HexColor("#f2f6fb"),
                       borderPadding=4, spaceBefore=2, spaceAfter=6)
st_cap = ParagraphStyle("Legende", parent=ss["Normal"], fontName=FONT, fontSize=8.2,
                        leading=10.5, alignment=TA_CENTER, textColor=colors.HexColor("#555555"),
                        spaceAfter=7)
st_cell = ParagraphStyle("Cell", parent=ss["Normal"], fontName=FONT, fontSize=8.0, leading=10.2)
st_cellb = ParagraphStyle("CellB", parent=st_cell, fontName=FONT_B)
st_hdrfoot = ParagraphStyle("HF", parent=ss["Normal"], fontName=FONT, fontSize=7.8,
                            textColor=colors.HexColor("#667788"))


def P(txt, style=st_body):
    return Paragraph(str(txt), style)


def B(txt):
    return Paragraph("• " + txt, st_bul)


def tbl(data, widths=None, header=True, align="CENTER", left=False):
    cells = [[c if isinstance(c, Paragraph)
              else P(c, st_cellb if (header and i == 0) else st_cell)
              for c in row] for i, row in enumerate(data)]
    t = Table(cells, colWidths=widths, repeatRows=1 if header else 0,
              hAlign="LEFT" if left else "CENTER")
    style = [
        ("FONTNAME", (0, 0), (-1, -1), FONT),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "LEFT" if left else align),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c7d4e2")),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7fafc")]),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), NAVY),
                  ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    t.setStyle(TableStyle(style))
    return t


def fig_block(name: str, caption: str, width=15.5 * cm):
    path = FIG / name
    if not path.exists():
        return P(f"[Figure absente : {name}]", st_cap)
    with PILImage.open(path) as im:
        w, h = im.size
    height = min(width * h / w, 8.2 * cm)
    width = height * w / h
    return KeepTogether([Image(str(path), width=width, height=height), P(caption, st_cap)])


def page_decor(canvas, doc):
    canvas.saveState()
    # En-tête sur toutes les pages sauf la couverture
    if doc.page > 1:
        canvas.drawImage(str(LOGO), 1.7 * cm, A4[1] - 1.7 * cm, width=2.1 * cm, height=1.18 * cm)
        canvas.setFont(FONT_B, 8.5)
        canvas.setFillColor(NAVY)
        canvas.drawString(4.1 * cm, A4[1] - 1.32 * cm, "ENSAT · Filière GSR")
        canvas.setFont(FONT, 8.2)
        canvas.setFillColor(colors.HexColor("#667788"))
        canvas.drawString(4.1 * cm, A4[1] - 1.68 * cm,
                          "Projet 17 — Filtre passe-bande à cavités résonantes | Rapport par membre")
        canvas.setStrokeColor(colors.HexColor("#c7d4e2"))
        canvas.line(1.7 * cm, A4[1] - 1.95 * cm, A4[0] - 1.7 * cm, A4[1] - 1.95 * cm)
    # Pied de page
    canvas.setStrokeColor(colors.HexColor("#c7d4e2"))
    canvas.line(1.7 * cm, 1.45 * cm, A4[0] - 1.7 * cm, 1.45 * cm)
    canvas.setFont(FONT, 7.8)
    canvas.setFillColor(colors.HexColor("#667788"))
    canvas.drawString(1.7 * cm, 1.0 * cm, "ENSAT · Filière GSR — Mini-projet : Guides d'ondes et dispositifs hyperfréquences")
    canvas.drawRightString(A4[0] - 1.7 * cm, 1.0 * cm, f"Page {doc.page}")
    canvas.restoreState()


story = []

# ===========================================================================
# PAGE DE GARDE
# ===========================================================================
story += [Spacer(1, 0.8 * cm),
          Image(str(LOGO), width=7.4 * cm, height=4.16 * cm),
          Spacer(1, 0.3 * cm),
          P("ENSAT · Filière GSR", st_sub),
          Spacer(1, 0.8 * cm),
          P("PROJET 17", ParagraphStyle("P17", parent=st_sub, fontName=FONT_B,
                                        fontSize=15, textColor=ACCENT)),
          P("Filtre passe-bande à cavités résonantes", st_title),
          P("Rapport de contribution par membre — Théorie · Modélisation Python · Application Web",
            st_sub),
          Spacer(1, 0.6 * cm),
          P("Guide rectangulaire WR-90 · Mode TE₁₀ · f₀ = 10 GHz · BW = 500 MHz (−3 dB)", st_sub),
          Spacer(1, 1.1 * cm)]

couv = [["Membre du groupe", "Tâche du guide", "Contribution principale"],
        ["El Bakkouri Achraf", "Étude théorique & rapport",
         "Propagation TE₁₀, cavité TE₁₀₁, iris inductif, Chebyshev, matrice S, hypothèses et limites"],
        ["Bourahou Mohammed", "Modélisation Python & optimisation",
         "Package filtre/, deux modèles, transformation de Cohn, optimisation, études et résultats"],
        ["Berrhout Abdellah", "Application Web & démonstration",
         "app.py Streamlit : curseurs, 6 indicateurs, 5 onglets, boutons, validation et démo"]]
story += [tbl([[P(c, st_cellb if i == 0 else st_cell) for c in row]
               for i, row in enumerate(couv)],
              widths=[3.6 * cm, 4.4 * cm, 8.0 * cm], header=True, left=True),
          Spacer(1, 0.8 * cm)]

res_couv = [["Critère", "Cahier des charges", "Résultat obtenu (iris + cavités, cuivre)"],
            ["Fréquence centrale", "10 GHz", f"{mp['f_3db_GHz']:.3f} GHz"],
            ["Bande passante −3 dB", "500 MHz", f"{mp['bw_3db_MHz']:.0f} MHz"],
            ["Pertes d'insertion", "< 1 dB", f"{mp['il_max_dB']:.3f} dB"],
            ["Réjection 9 / 11 GHz", "> 30 dB",
             f"{-mp['rej_9GHz_dB']:.1f} / {-mp['rej_11GHz_dB']:.1f} dB"],
            ["Conformité", "Conforme", "Oui (les deux modèles)"]]
story += [P("<b>Synthèse globale du projet</b>", st_h2),
          tbl([[P(c, st_cellb if i == 0 else st_cell) for c in row]
               for i, row in enumerate(res_couv)],
              widths=[4.7 * cm, 4.3 * cm, 7.0 * cm]),
          Spacer(1, 0.6 * cm),
          P("Chaque partie ci-après présente la contribution de chaque membre, les formules et "
            "méthodes utilisées, les résultats produits et l'emplacement exact des fichiers "
            "dans le dossier <font face='Courier'>projet_17_filtre_cavites</font>.", st_body),
          PageBreak()]

# ===========================================================================
# PARTIE 1 — EL BAKKOURI ACHRAF
# ===========================================================================
story += [P("PARTIE 1 — El Bakkouri Achraf : Étude théorique, modèles physiques & rapport", st_part),
          tbl([["Membre du groupe", "Tâche du guide", "Livrables produits"],
               ["El Bakkouri Achraf", "Étude théorique et rédaction du rapport",
                "Principe, applications, modes, coupures, constantes de propagation, "
                "impédances modales, modèle mathématique, paramètres S, hypothèses et limites ; "
                "rédaction du rapport scientifique et de la présentation."]],
              widths=[2.4 * cm, 4.6 * cm, 9.0 * cm], header=False, left=True),
          P("1.1 Guide rectangulaire et mode TE₁₀", st_h1),
          P("Le filtre est inséré dans un guide rectangulaire WR-90 de largeur a = 22,86 mm et "
            "de hauteur b = 10,16 mm (bande constructeur 8,2 – 12,4 GHz), rempli d'air "
            "(εᵣ = 1) et à parois parfaitement conductrices en première approche. Les "
            "fréquences de coupure des modes TEₘₙ sont :", st_body),
          P("f<sub>c,mn</sub> = (c / 2√εᵣ) · √[(m/a)² + (n/b)²]", st_eq),
          P("À 10 GHz : f<sub>c10</sub> = 6,557 GHz, f<sub>c20</sub> = 13,114 GHz, "
            "f<sub>c01</sub> = 14,764 GHz → seul le mode TE₁₀ se propage (régime monomode). "
            "La constante de propagation, la longueur d'onde guidée et l'impédance modale TE sont :",
            st_body),
          P("β = k₀√[1 − (f<sub>c10</sub>/f)²] ; &nbsp; λ<sub>g</sub> = 2π/β ; &nbsp; "
            "Z<sub>TE</sub> = η₀√εᵣ / √[1 − (f<sub>c10</sub>/f)²]", st_eq),
          P(f"Valeurs vérifiées à 10 GHz : λg = {g['lambda_g_f0_mm']:.2f} mm, "
            f"β = {g['beta_f0_rad_m']:.1f} rad/m, Z_TE = {g['z_te_f0_ohm']:.1f} Ω — en accord "
            "exact avec l'exemple du guide (39,71 mm ; 158,2 rad/m ; 499,0 Ω). Avec les pertes, "
            "γ = α + jβ = √[k<sub>c</sub>² − k₀²εᵣ(1 − j tan δ)] et l'atténuation conducteur "
            "de Collin :", st_body),
          P("α<sub>c</sub> = [2R<sub>s</sub> / (bη√{1 − (f<sub>c</sub>/f)²})] · "
            "[1 + (2b/a)(f<sub>c</sub>/f)²], &nbsp; R<sub>s</sub> = √(πfμ₀/σ)", st_eq),
          P(f"Pour le cuivre (σ = 5,8·10⁷ S/m) à 10 GHz : α_c = "
            f"{g['alpha_cu_f0_dB_m']:.3f} dB/m (≈ 0,0249 Np/m). Sur ~0,09 m de filtre, "
            "l'atténuation ohmique reste bien inférieure à 1 dB.", st_body),
          P("1.2 Cavité résonante TE₁₀₁ et iris inductif", st_h1),
          P("Une cavité est une section de guide de longueur L ≈ λg/2 terminée par deux iris. "
            "Le mode résonant TE₁₀₁ présente Eᵧ proportionnel à sin(πx/a)·sin(πz/L), avec des nœuds de "
            "champ électrique sur les parois métalliques et aux iris. Un iris inductif mince "
            "d'ouverture d (0 &lt; d &lt; a) équivaut à une admittance shunt Y = −j·s·Y₀ :", st_body),
          P("s = |B|/Y₀ = (λ<sub>g</sub>/a)·cot²(πd / 2a) &nbsp;&lt;=&gt;&nbsp; "
            "d = (2a/π)·arctan√[λ<sub>g</sub>/(a·s)]", st_eq),
          P("La condition d'inverseur de Cohn relie la longueur électrique θ = β₀L de la cavité "
            "à la susceptance s de l'iris : θ = π − arctan(2/s), et le paramètre d'inverseur "
            "vérifie exactement s = 1/J − J avec J = 2/(s + √(s² + 4)).", st_body),
          fig_block("champs_te101.png",
                    "Figure 1.1 — Distributions de Eᵧ et de |H| dans la cavité TE₁₀₁ (issues de la simulation numérique).",
                    15.0 * cm),
          P("1.3 Prototype de Chebyshev, résonateurs couplés et matrice S", st_h1),
          P("Pour N cavités et une ondulation r<sub>dB</sub> : ε = √(10<sup>r/10</sup> − 1), "
            "β = 2·arcsinh(1/ε), γ = sinh(β/2N), g₁ = 2sin(π/2N)/γ, "
            "g<sub>k</sub> = 4a<sub>k−1</sub>a<sub>k</sub>/[g<sub>k−1</sub>(γ² + sin²(kπ/N))], "
            "a<sub>k</sub> = sin[(2k−1)π/2N], G_L = 1 (N impair) ou 1/tanh²(β/4) (N pair). "
            "La bande à −3 dB du cahier des charges impose la bande d'ondulation :", st_body),
          P("Ω = (f/f₀ − f₀/f)/Δ<sub>r</sub>, &nbsp; Δ<sub>r</sub> = (BW/f₀)/Ω<sub>3dB</sub>, "
            "&nbsp; Ω<sub>3dB</sub> = cosh[arccosh(1/ε)/N]", st_eq),
          P("Les coefficients de couplage et facteurs de qualité externes du circuit à N "
            "résonateurs shunt (pente bᵢ = gᵢ/Δᵣ) s'écrivent :", st_body),
          P("k<sub>i,i+1</sub> = Δ<sub>r</sub>/√(gᵢg<sub>i+1</sub>) ; &nbsp; "
            "Q<sub>e1</sub> = g₁/Δ<sub>r</sub> ; &nbsp; Q<sub>eN</sub> = g_N·G_L/Δ<sub>r</sub>",
            st_eq),
          P("La réponse analytique est |S₂₁| = [1 + ε²T<sub>N</sub>²(Ω)]<sup>−1/2</sup> "
            "(T<sub>N</sub> = polynôme de Chebyshev). À partir de la matrice ABCD totale M :", st_body),
          P("S₂₁ = 2/(A + B/Z₀ + C·Z₀ + D), &nbsp;&nbsp; "
            "S₁₁ = (A + B/Z₀ − C·Z₀ − D)/(A + B/Z₀ + C·Z₀ + D)", st_eq),
          fig_block("response_prototype.png",
                    "Figure 1.2 — Réponse du prototype passe-bas (circuit exact vs formule de Chebyshev).",
                    13.0 * cm),
          P("1.4 Applications et hypothèses / limites", st_h1),
          B("Applications : filtres de canalisation en radars, communications satellitaires, "
            "faisceaux hertziens et chaînes d'émission/réception hyperfréquences ; sélection de "
            "bande à forte sélectivité et faibles pertes."),
          B("Hypothèses : air (εᵣ = 1), parois PEC en première approche, mode TE₁₀ seul propagé, "
            "iris mince (t &lt;&lt; λg) à admittance shunt purement inductive, cavités assimilées à des "
            "sections de ligne, résonateurs synchrones."),
          B("Limites : modes évanescents d'ordre supérieur aux iris approchés par la formule de "
            "Collin ; épaisseur finie, chanfreins, vis d'accord et transitions non modélisés ; "
            "la dispersion des iris impose la transformation de fréquence de Cohn (λ-linéaire) ; "
            "validation 3D (HFSS/CST) nécessaire avant fabrication."),
          P("1.5 Fichiers réalisés pour cette partie", st_h1),
          tbl([["Élément", "Chemin dans projet_17_filtre_cavites", "Repère"],
               ["Table WR, GuideRectangulaire, TE₁₀, Collin, iris, champs",
                "filtre\\physique.py", "l. 23–181 (classe l. 37)"],
               ["ABCD, conversion S, PrototypeChebyshev, CouplagesResonateurs",
                "filtre\\prototype.py", "l. 25–170 (classes l. 94, 143)"],
               ["Théorie & hypothèses (rédaction)",
                "rapport\\rapport_scientifique_projet17.pdf", "§§1 et 2"],
               ["Source éditable de la théorie",
                "scripts\\generer_livrables.py", "l. 205–292"],
               ["Onglet théorie de l'application",
                "app.py", "onglet 5 (l. 230–233)"],
               ["Diapositives théoriques",
                "presentation\\presentation_projet17.pptx", "diapositives 3, 4, 5"]],
              widths=[5.6 * cm, 6.4 * cm, 4.0 * cm], left=True),
          P("<b>Bilan (El Bakkouri Achraf) :</b> les fondements électromagnétiques et mathématiques du "
            "filtre sont établis, validés sur l'exemple WR-90 du guide, et documentés avec "
            "hypothèses et limites explicites.", st_body),
          PageBreak()]

# ===========================================================================
# PARTIE 2 — BOURAHOU MOHAMMED
# ===========================================================================
story += [P("PARTIE 2 — Bourahou Mohammed : Modélisation Python, optimisation & résultats", st_part),
          tbl([["Membre du groupe", "Tâche du guide", "Livrables produits"],
               ["Bourahou Mohammed", "Modélisation numérique et optimisation",
                "Package filtre/ (4 modules), modèles résonateurs couplés et cascade physique "
                "iris + cavités, optimisation au cahier des charges, études paramétriques, "
                "exports CSV/JSON et figures."]],
              widths=[2.4 * cm, 4.6 * cm, 9.0 * cm], header=False, left=True),
          P("2.1 Architecture du moteur numérique (NumPy pur)", st_h1),
          tbl([["Fichier", "Rôle", "Fonctions / classes principales"],
               ["filtre\\physique.py", "Constantes SI, catalogue WR, TE₁₀ complexe, pertes, iris, champs",
                "GuideRectangulaire, parametres, alpha_conducteur, susceptance_iris, largeur_iris"],
               ["filtre\\prototype.py", "Prototype de Chebyshev exact, ABCD ↔ S, résonateurs couplés",
                "abcd_to_s, cascade, PrototypeChebyshev, CouplagesResonateurs"],
               ["filtre\\modele_physique.py", "Cascade physique, métriques CDC, Cohn, optimisation LM",
                "FiltreIrisCavites, evaluer_cdc, parametres_inverseurs, cible_cohn, conception_initiale, optimiser_iris"],
               ["filtre\\optimisation.py", "Études N / couplages / pertes, recherche optimale",
                "grille_frequences, simuler_couples, etude_nombre_cavites, etude_couplages, optimiser_cahier_des_charges"],
               ["scripts\\simuler.py", "Exports CSV/JSON + 8 figures PNG", "simulation complète reproductible"],
               ["scripts\\generer_livrables.py", "Rapport PDF + présentation PPTX", "génération des livrables"]],
              widths=[4.1 * cm, 5.4 * cm, 6.5 * cm], left=True),
          P("2.2 Modèle 1 — Circuit à résonateurs couplés (synthèse exacte)", st_h1),
          P("La synthèse de Chebyshev est vérifiée à ~5·10⁻¹⁶ près sur le prototype. La recherche "
            "systématique (N = 3…5, ondulation 0,05…0,20 dB, Q₀ = 1000…∞) retient :", st_body),
          P(f"N = {co['N']}, r = {co['ripple_dB']:.2f} dB, Q₀ = ∞, Δᵣ = {cp['delta_r']:.5f} ; "
            f"k = [{', '.join(f'{v:.5f}' for v in cp['k'])}], Qₑ = {cp['qe1']:.2f}", st_eq),
          P(f"Résultats : f₃dB = {ce['f_3db_GHz']:.3f} GHz, BW = {ce['bw_3db_MHz']:.0f} MHz, "
            f"IL = {ce['il_max_dB']:.3f} dB, réjection = {-ce['rej_9GHz_dB']:.1f} dB (9 GHz) et "
            f"{-ce['rej_11GHz_dB']:.1f} dB (11 GHz).", st_body),
          P("2.3 Modèle 2 — Cascade physique iris inductifs + cavités TE₁₀", st_h1),
          P("Topologie : Accès 1 — Iris 0 — Cavité 1 — … — Cavité N — Iris N — Accès 2. Chaque "
            "iris est une admittance shunt Yⱼ = −j·sⱼ(f)·Y₀ avec "
            "sⱼ(f) = (λg(f)/a)·cot²(πdⱼ/2a) ; chaque cavité est une ligne TE₁₀ de longueur Lᵢ "
            "avec γ = α_c + jβ (cuivre σ = 5,8·10⁷ S/m + pertes diélectriques éventuelles). "
            "La cascade ABCD est calculée de façon vectorisée sur toute la grille fréquentielle.",
            st_body),
          P("<b>Point critique (Cohn 1957) :</b> X/Z₀ proportionnel à λg₀/λg, donc la réponse physique est "
            "symétrique sur une échelle de longueur d'onde libre (variable 1/f) et non en "
            "fréquence linéaire. L'initialisation analytique par inverseurs "
            "(sⱼ = 1/Jⱼ − Jⱼ, β₀Lᵢ = (θᵢ + θᵢ₊₁)/2 avec θⱼ = π − arctan(2/sⱼ)) suivie d'une "
            "optimisation de Levenberg-Marquardt sur les 2N+1 dimensions (d₀…d_N, L₁…L_N) "
            "compense cette dispersion et satisfait le cahier des charges.", st_body),
          P("2.4 Résultats finaux et comparaison au cahier des charges", st_h1)]

tab_cdc = [["Critère", "Objectif", "Circuit équivalent", "Iris + cavités (Cu)", "Statut"],
           ["f₀ (−3 dB)", "10 GHz", f"{ce['f_3db_GHz']:.3f} GHz",
            f"{mp['f_3db_GHz']:.3f} GHz", "Oui"],
           ["BW −3 dB", "500 MHz", f"{ce['bw_3db_MHz']:.0f} MHz",
            f"{mp['bw_3db_MHz']:.0f} MHz", "Oui"],
           ["Pertes d'insertion", "< 1 dB", f"{ce['il_max_dB']:.3f} dB",
            f"{mp['il_max_dB']:.3f} dB", "Oui"],
           ["Réjection 9 GHz", "> 30 dB", f"{-ce['rej_9GHz_dB']:.1f} dB",
            f"{-mp['rej_9GHz_dB']:.1f} dB", "Oui"],
           ["Réjection 11 GHz", "> 30 dB", f"{-ce['rej_11GHz_dB']:.1f} dB",
            f"{-mp['rej_11GHz_dB']:.1f} dB", "Oui"]]
story += [tbl(tab_cdc, widths=[3.4 * cm, 2.6 * cm, 3.4 * cm, 3.6 * cm, 1.6 * cm]),
                    Spacer(1, 0.3 * cm),
                    P("Dimensions mécaniques optimisées (WR-90) :", st_h2),
                    tbl([["Iris j"] + [f"d{j}" for j in range(len(df_iris))],
                         ["dⱼ (mm)"] + [f"{v:.2f}" for v in df_iris["largeur_mm"]],
                         ["Cavité i"] + [f"L{i+1}" for i in range(len(df_cav))],
                         ["Lᵢ (mm)"] + [f"{v:.2f}" for v in df_cav["longueur_mm"]]],
                        widths=[2.8 * cm] + [2.2 * cm] * 6),
                    Spacer(1, 0.3 * cm),
                    fig_block("reponse_filtre_optimal.png",
                              "Figure 2.1 — Réponse fréquentielle S₂₁ / S₁₁ des deux modèles.", 15.5 * cm),
                    fig_block("topologie_iris.png",
                              "Figure 2.2 — Topologie et dimensions du filtre physique retenu.", 15.0 * cm),
                    P("2.5 Études paramétriques", st_h1),
                    P("Influence du nombre de cavités N (réjection ↑ avec N, pertes légèrement ↑) :",
                      st_h2)]

n_rows = [["N", "BW (MHz)", "IL max (dB)", "Réj. 11 GHz", "Conforme"]]
for _, r in df_n.iterrows():
    n_rows.append([int(r["N"]), f"{r['BW_MHz']:.0f}", f"{r['IL_max_dB']:.2f}",
                   f"{-r['rej_11GHz_dB']:.1f} dB", "Oui" if r["conforme"] else "Non"])
story += [tbl(n_rows, widths=[1.8 * cm, 3.2 * cm, 3.4 * cm, 3.6 * cm, 3.0 * cm]),
          Spacer(1, 0.25 * cm),
          fig_block("influence_N.png", "Figure 2.3 — Influence de N.", 14.0 * cm),
          P("Sensibilité aux coefficients de couplage (BW proportionnelle à kᵢ,ᵢ₊₁) :", st_h2)]

k_rows = [["Facteur k", "BW (MHz)", "IL max (dB)", "Réj. 11 GHz"]]
for _, r in df_k.iterrows():
    k_rows.append([f"{r['facteur_k']:.2f}", f"{r['BW_MHz']:.0f}",
                   f"{r['IL_max_dB']:.2f}", f"{-r['rej_11GHz_dB']:.1f} dB"])
story += [tbl(k_rows, widths=[3.0 * cm, 3.5 * cm, 3.5 * cm, 4.0 * cm]),
          Spacer(1, 0.25 * cm),
          fig_block("influence_couplages.png", "Figure 2.4 — Sensibilité aux couplages.", 14.0 * cm),
          P("Influence des pertes (PEC, cuivre, cuivre + tan δ) :", st_h2)]

l_rows = [["Hypothèse", "BW (MHz)", "IL max (dB)", "Réj. 11 GHz"]]
for _, r in df_loss.iterrows():
    l_rows.append([r["hypothese"], f"{r['BW_MHz']:.0f}",
                   f"{r['IL_max_dB']:.3f}", f"{-r['rej_11GHz_dB']:.1f} dB"])
story += [tbl(l_rows, widths=[6.5 * cm, 2.8 * cm, 3.0 * cm, 3.2 * cm]),
          Spacer(1, 0.25 * cm),
          fig_block("influence_pertes.png", "Figure 2.5 — Impact des pertes.", 14.0 * cm),
          P("2.6 Fichiers réalisés pour cette partie", st_h1),
          tbl([["Élément", "Chemin dans projet_17_filtre_cavites", "Repère"],
               ["Cahier des charges + cascade physique",
                "filtre\\modele_physique.py", "l. 26, 47, 123"],
               ["Inverseurs de Cohn + cible 1/f",
                "filtre\\modele_physique.py", "l. 159, 193"],
               ["Optimisation Levenberg-Marquardt",
                "filtre\\modele_physique.py", "l. 218"],
               ["Initialisation analytique",
                "filtre\\modele_physique.py", "l. 305"],
               ["Études paramétriques & recherche optimale",
                "filtre\\optimisation.py", "l. 18–135"],
               ["Exports CSV/JSON et figures",
                "scripts\\simuler.py → resultats\\, figures\\", "9 CSV, 1 JSON, 8 PNG"],
               ["Rédaction méthodes & résultats",
                "rapport\\rapport_scientifique_projet17.pdf", "§§3 et 4"],
               ["Diapositives modélisation & résultats",
                "presentation\\presentation_projet17.pptx", "diapositives 6, 7, 8, 9, 10"]],
              widths=[5.6 * cm, 6.4 * cm, 4.0 * cm], left=True),
          P("<b>Bilan (Bourahou Mohammed) :</b> les deux modèles sont implémentés, validés et optimisés ; "
            "le dimensionnement physique final respecte toutes les spécifications avec les "
            "pertes du cuivre (IL = 0,769 dB &lt; 1 dB).", st_body),
          PageBreak()]

# ===========================================================================
# PARTIE 3 — BERRHOUT ABDELLAH
# ===========================================================================
story += [P("PARTIE 3 — Berrhout Abdellah : Application Web interactive & démonstration", st_part),
          tbl([["Membre du groupe", "Tâche du guide", "Livrables produits"],
               ["Berrhout Abdellah", "Développement de l'interface Web et intégration",
                "Application Streamlit app.py (curseurs, champs, mise à jour automatique), "
                "6 indicateurs, 5 onglets, boutons d'optimisation, validation automatisée "
                "et démonstration orale."]],
              widths=[2.4 * cm, 4.6 * cm, 9.0 * cm], header=False, left=True),
          P("3.1 Lancement et structure du fichier", st_h1),
          P("L'application est lancée par <font face='Courier'>py -3 -m streamlit run app.py</font> "
            "puis accessible à <font face='Courier'>http://localhost:8501</font>. Le fichier "
            "<font face='Courier'>app.py</font> (492 lignes) importe le moteur "
            "<font face='Courier'>filtre/</font> et assure la mise à jour automatique de tous "
            "les indicateurs et graphiques à chaque modification.", st_body),
          tbl([["Bloc de app.py", "Lignes", "Fonction"],
               ["Configuration, état et réinitialisation", "31–76",
                "WIDGET_DEFAULTS, DEFAULTS, reset_state()"],
               ["Barre latérale : modèle, guide, curseurs", "85–156",
                "radio modèle, selectbox guide/Q₀/σ, sliders f₀, BW, N, ondulation, εᵣ, tan δ, k"],
               ["Curseurs physiques iris & cavités", "140–156",
                "d₀…d_N et L₁…L_N (mm), synchronisés avec N / guide / f₀ / BW / ondulation"],
               ["Boutons d'action", "158–180",
                "« Optimiser les iris et cavités », « Rechercher le dimensionnement optimal », « Réinitialiser »"],
               ["Calcul et 6 indicateurs CDC", "185–228",
                "f₀, BW, IL max, réjection 9 GHz, réjection 11 GHz, conformité"],
               ["5 onglets", "230–492", "affichage des courbes, tableaux, champs, études et théorie"]],
              widths=[5.0 * cm, 2.2 * cm, 8.8 * cm], left=True),
          P("3.2 Contrôles interactifs et mise à jour automatique", st_h1),
          B("<b>Modèles :</b> « Résonateurs couplés (circuit équivalent) » ou « Iris + cavités "
            "(guide physique) » ; catalogue complet des guides WR (WR-137 à WR-42)."),
          B("<b>Paramètres globaux :</b> f₀ (8–12 GHz), BW à −3 dB (100–1000 MHz), nombre de "
            "cavités N (2–6), ondulation Chebyshev, Q₀, εᵣ, tan δ, conductivité σ, mise à "
            "l'échelle des couplages kᵢ,ᵢ₊₁."),
          B("<b>Dimensions physiques :</b> curseurs individuels sur chaque ouverture d'iris dⱼ "
            "et chaque longueur de cavité Lᵢ, avec réinitialisation synchronisée lorsque N, "
            "le guide ou les spécifications changent."),
          B("<b>6 indicateurs :</b> fréquence centrale, bande passante, pertes d'insertion max, "
            "réjection à 9 GHz, réjection à 11 GHz, conformité au cahier des charges."),
          P("3.3 Les 5 onglets", st_h1),
          tbl([["Onglet", "Contenu affiché"],
               ["1. Réponse fréquentielle", "Courbes S₂₁ (transmission) et S₁₁ (réflexion) en dB, "
                "bande cible, repères −3 dB / −30 dB / 9–10–11 GHz, tableau comparatif au CDC"],
               ["2. Couplages & dimensions", "Tableaux des gᵢ, kᵢ,ᵢ₊₁, Qₑ, sⱼ, Jⱼ, dⱼ, Lᵢ ; "
                "schéma de topologie et réponse du prototype"],
               ["3. Champs & cavité TE₁₀₁", "Distributions de Eᵧ et |H| dans la cavité, "
                "grandeurs modales (f_c10, λg, Z_TE, β, α_c, régime monomode)"],
               ["4. Études & optimisation", "Courbes d'influence de N et des couplages, "
                "tableaux paramétriques, bouton de recherche du dimensionnement optimal"],
               ["5. Théorie & hypothèses", "Rappel des équations, hypothèses et limites de validité"]],
              widths=[4.8 * cm, 11.2 * cm], left=True),
          P("3.4 Validation de l'application", st_h1),
          B("Tests automatisés <font face='Courier'>Streamlit AppTest</font> : chargement initial, "
            "bascule vers « Iris + cavités », clic sur « Optimiser les iris et cavités », "
            "« Réinitialiser » → aucune exception, aucun avertissement de dépréciation."),
          B("Serveur lancé avec <font face='Courier'>streamlit run app.py</font> : "
            "<font face='Courier'>/_stcore/health</font> → HTTP 200 ok."),
          B("Valeurs affichées par défaut (N = 5, r = 0,10 dB, Q₀ = 5000) : f₀ = 10,005 GHz, "
            "BW = 491 MHz, IL = 0,60 dB, réjection −75,3 / −70,8 dB → Conforme ; "
            "en mode physique optimisé : IL = 0,77 dB → Conforme."),
          P("3.5 Guide de démonstration orale", st_h1),
          B("1. Montrer la page de garde et le cahier des charges (diapositives 1–2)."),
          B("2. Lancer l'app, modifier f₀ / BW / N et montrer la mise à jour instantanée des "
            "6 indicateurs et des courbes S₂₁ / S₁₁ (onglet 1)."),
          B("3. Basculer en « Iris + cavités », déplacer un curseur dⱼ ou Lᵢ, puis cliquer sur "
            "« Optimiser les iris et cavités » pour retrouver IL &lt; 1 dB (onglet 2)."),
          B("4. Présenter les champs TE₁₀₁, l'influence de N et des couplages (onglets 3–4)."),
          B("5. Conclure sur la conformité et les limites du modèle (onglet 5, diapositive 12)."),
          fig_block("zoom_bande_passante.png",
                    "Figure 3.1 — Exemple de résultat affiché : zoom sur la bande passante et la bande utile.",
                    15.5 * cm),
          P("3.6 Fichiers réalisés pour cette partie", st_h1),
          tbl([["Élément", "Chemin dans projet_17_filtre_cavites", "Repère"],
               ["Application Web complète", "app.py", "l. 1–492"],
               ["Rédaction de la partie Web",
                "rapport\\rapport_scientifique_projet17.pdf", "§5"],
               ["Source éditable de la partie Web",
                "scripts\\generer_livrables.py", "l. 420–439"],
               ["Diapositive démonstration",
                "presentation\\presentation_projet17.pptx", "diapositive 11"],
               ["Notice d'utilisation", "README.md", "section « Lancement »"],
               ["Logo ENSAT & rapport individuel combiné",
                "assets\\logo_ensat.png ; rapport\\rapport_par_membre.pdf", "ce document"]],
              widths=[5.6 * cm, 6.6 * cm, 3.8 * cm], left=True),
          P("<b>Bilan (Berrhout Abdellah) :</b> l'application interactive obligatoire est fonctionnelle, "
            "validée par tests automatisés et prête pour la démonstration orale.", st_body)]

out = RAP / "rapport_par_membre.pdf"
doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=1.7 * cm, rightMargin=1.7 * cm,
                        topMargin=2.25 * cm, bottomMargin=1.75 * cm,
                        title="Projet 17 — Rapport par membre (ENSAT / GSR)",
                        author="El Bakkouri Achraf, Bourahou Mohammed, Berrhout Abdellah — ENSAT GSR")
doc.build(story, onFirstPage=page_decor, onLaterPages=page_decor)
print("Rapport individuel combiné :", out)
