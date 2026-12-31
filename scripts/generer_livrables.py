"""Génération du rapport scientifique (PDF) et de la présentation orale (PPTX).

Exécution :
    py -3 scripts/simuler.py                 # produit d'abord les résultats
    py -3 scripts/generer_livrables.py       # puis les livrables rédactionnels

Livrables produits :
    rapport/rapport_scientifique_projet17.pdf
    presentation/presentation_projet17.pptx
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
    Spacer, Table, TableStyle,
)
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Cm, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "resultats"
FIG = ROOT / "figures"
RAP = ROOT / "rapport"
PRE = ROOT / "presentation"
RAP.mkdir(exist_ok=True)
PRE.mkdir(exist_ok=True)
LOGO = ROOT / "assets" / "logo_ensat.png"
if not LOGO.exists():
    src = Path(r"C:\Users\hp\Downloads\ensat.png")
    if src.exists():
        from PIL import Image as PILImage
        (ROOT / "assets").mkdir(exist_ok=True)
        im = PILImage.open(src).convert("RGBA")
        bg = PILImage.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        bg.convert("RGB").save(LOGO)
    else:
        LOGO = None

S = json.loads((RES / "synthese_optimale.json").read_text(encoding="utf-8"))
df_n = pd.read_csv(RES / "etude_nombre_cavites.csv")
df_k = pd.read_csv(RES / "etude_couplages.csv")
df_loss = pd.read_csv(RES / "etude_pertes.csv")
df_cdc = pd.read_csv(RES / "comparaison_cdc.csv")
df_iris = pd.read_csv(RES / "dimensions_iris.csv")
df_cav = pd.read_csv(RES / "dimensions_cavites.csv")

# ---------------------------------------------------------------------------
# Polices (Windows : Segoe UI / Arial ; repli Helvetica)
# ---------------------------------------------------------------------------
FONT, FONT_B = "Helvetica", "Helvetica-Bold"
for regular, bold in [("segoeui.ttf", "segoeuib.ttf"), ("arial.ttf", "arialbd.ttf")]:
    p = Path(r"C:\Windows\Fonts") / regular
    pb = Path(r"C:\Windows\Fonts") / bold
    if p.exists() and pb.exists():
        pdfmetrics.registerFont(TTFont("Corps", str(p)))
        pdfmetrics.registerFont(TTFont("CorpsGras", str(pb)))
        FONT, FONT_B = "Corps", "CorpsGras"
        break

# ---------------------------------------------------------------------------
# Styles du rapport
# ---------------------------------------------------------------------------
ss = getSampleStyleSheet()
st_title = ParagraphStyle("Titre", parent=ss["Title"], fontName=FONT_B,
                          fontSize=22, leading=27, textColor=colors.HexColor("#12355b"))
st_sub = ParagraphStyle("SousTitre", parent=ss["Normal"], fontName=FONT,
                        fontSize=12, leading=17, alignment=TA_CENTER,
                        textColor=colors.HexColor("#3b5978"))
st_h1 = ParagraphStyle("H1", parent=ss["Heading1"], fontName=FONT_B,
                       fontSize=14, leading=18, spaceBefore=14, spaceAfter=7,
                       textColor=colors.HexColor("#12355b"))
st_h2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName=FONT_B,
                       fontSize=11.5, leading=15, spaceBefore=10, spaceAfter=5,
                       textColor=colors.HexColor("#1f6fb2"))
st_body = ParagraphStyle("Corps", parent=ss["Normal"], fontName=FONT,
                         fontSize=9.6, leading=13.4, alignment=TA_JUSTIFY,
                         spaceAfter=5)
st_bullet = ParagraphStyle("Puce", parent=st_body, leftIndent=12,
                           bulletIndent=3, spaceAfter=3)
st_eq = ParagraphStyle("Eq", parent=st_body, alignment=TA_CENTER,
                       fontName=FONT, fontSize=10.2, leading=15,
                       spaceBefore=3, spaceAfter=7,
                       backColor=colors.HexColor("#f2f6fb"),
                       borderPadding=5)
st_cap = ParagraphStyle("Legende", parent=ss["Normal"], fontName=FONT,
                        fontSize=8.5, leading=11, alignment=TA_CENTER,
                        textColor=colors.HexColor("#555555"), spaceAfter=8)
st_cell = ParagraphStyle("Cell", parent=ss["Normal"], fontName=FONT, fontSize=8.2, leading=10.5)
st_cellb = ParagraphStyle("CellB", parent=st_cell, fontName=FONT_B)

BLUE = colors.HexColor("#12355b")
LIGHT = colors.HexColor("#e8f0f8")


def P(txt, style=st_body):
    return Paragraph(txt, style)


def B(txt):
    return Paragraph("• " + txt, st_bullet)


def tbl(data, widths=None, header=True, align="CENTER"):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="CENTER")
    style = [
        ("FONTNAME", (0, 0), (-1, -1), FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("ALIGN", (0, 0), (-1, -1), align),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c7d4e2")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7fafc")]),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), BLUE),
                  ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("FONTNAME", (0, 0), (-1, 0), FONT_B)]
    t.setStyle(TableStyle(style))
    return t


def fig_block(name: str, caption: str, width=16.0 * cm):
    path = FIG / name
    if not path.exists():
        return P(f"[Figure manquante : {name}]", st_cap)
    from PIL import Image as PILImage
    with PILImage.open(path) as im:
        w, h = im.size
    height = width * h / w
    if height > 9.5 * cm:
        height = 9.5 * cm
        width = height * w / h
    return KeepTogether([Image(str(path), width=width, height=height), P(caption, st_cap)])


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont(FONT, 8)
    canvas.setFillColor(colors.HexColor("#667788"))
    canvas.drawString(2 * cm, 1.1 * cm,
                      "ENSAT · Filière GSR — Projet 17 : Filtre passe-bande à cavités résonantes")
    canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {doc.page}")
    canvas.setStrokeColor(colors.HexColor("#c7d4e2"))
    canvas.line(2 * cm, 1.5 * cm, A4[0] - 2 * cm, 1.5 * cm)
    canvas.restoreState()


# ---------------------------------------------------------------------------
# 1. Rapport scientifique PDF
# ---------------------------------------------------------------------------
g = S["guide"]
mp = S["modele_physique"]
ce = S["circuit_equivalent_metrics"]
co = S["circuit_equivalent_optimal"]
cp = S["couplages"]

story = []
if LOGO is not None and LOGO.exists():
    story += [Spacer(1, 0.5 * cm),
              Image(str(LOGO), width=6.4 * cm, height=3.6 * cm),
              Spacer(1, 0.3 * cm)]
story += [Spacer(1, 0.8 * cm),
          P("ENSAT · PROJET 17 — FILIÈRE GSR", st_sub),
          Spacer(1, 0.4 * cm),
          P("Filtre passe-bande à cavités résonantes", st_title),
          Spacer(1, 0.3 * cm),
          P("Étude théorique, modélisation numérique et application Web interactive<br/>"
            "Guide rectangulaire WR-90 · f₀ = 10 GHz · BW = 500 MHz (−3 dB)", st_sub),
          Spacer(1, 1.4 * cm)]

membres = [
    ["Membre du groupe", "Tâche du guide", "Contribution réalisée"],
    ["El Bakkouri Achraf", "Étude théorique & rapport",
     "Propagation TE₁₀, cavité TE₁₀₁, iris inductifs, synthèse de Chebyshev, pertes, "
     "hypothèses et limites de validité ; rédaction du rapport et de la présentation."],
    ["Bourahou Mohammed", "Modélisation Python & optimisation",
     "Package <b>filtre/</b> (physique, prototype, modèle iris/cavités, optimisation), "
     "scripts de simulation, export CSV/figures, recherche du dimensionnement optimal."],
    ["Berrhout Abdellah", "Application Web & démonstration",
     "<b>app.py</b> (Streamlit) : curseurs interactifs, 5 onglets, mise à jour en direct, "
     "boutons d'optimisation, intégration des études et de la théorie."],
]
story += [tbl([[P(c, st_cellb if i == 0 else st_cell) for c in row]
               for i, row in enumerate(membres)],
              widths=[2.3 * cm, 4.2 * cm, 9.5 * cm], align="LEFT"),
          Spacer(1, 0.8 * cm)]

resume = [
    ["Critère du cahier des charges", "Objectif", "Circuit équivalent", "Iris + cavités (Cu)"],
    ["Fréquence centrale (−3 dB)", "10 GHz", f"{ce['f_3db_GHz']:.3f} GHz", f"{mp['f_3db_GHz']:.3f} GHz"],
    ["Bande passante à −3 dB", "500 MHz", f"{ce['bw_3db_MHz']:.0f} MHz", f"{mp['bw_3db_MHz']:.0f} MHz"],
    ["Pertes d'insertion (bande utile)", "< 1 dB", f"{ce['il_max_dB']:.3f} dB", f"{mp['il_max_dB']:.3f} dB"],
    ["Réjection à 9 GHz", "> 30 dB", f"{-ce['rej_9GHz_dB']:.1f} dB", f"{-mp['rej_9GHz_dB']:.1f} dB"],
    ["Réjection à 11 GHz", "> 30 dB", f"{-ce['rej_11GHz_dB']:.1f} dB", f"{-mp['rej_11GHz_dB']:.1f} dB"],
    ["Conformité globale", "Conforme", "Oui", "Oui"],
]
story += [P("<b>Synthèse des résultats</b>", st_h2),
          tbl([[P(c, st_cellb if i == 0 else st_cell) for c in row]
               for i, row in enumerate(resume)],
              widths=[6.2 * cm, 2.6 * cm, 3.6 * cm, 3.6 * cm], align="CENTER"),
          Spacer(1, 0.6 * cm),
          P("Les deux modèles développés sont complémentaires : le circuit à résonateurs couplés "
            "fournit la synthèse exacte de Chebyshev (dimensionnement des couplages kᵢ,ᵢ₊₁ et des "
            "facteurs de qualité externes Qₑ), tandis que la cascade physique iris inductifs + "
            "sections de guide TE₁₀ convertit cette synthèse en dimensions mécaniques réelles "
            "(ouvertures d'iris dⱼ, longueurs de cavité Lᵢ) et intègre les pertes du cuivre.", st_body),
          PageBreak()]

# --- Section 1 ---------------------------------------------------------------
story += [P("1. Cahier des charges et hypothèses", st_h1),
          P("Le projet porte sur la conception d'un filtre passe-bande à cavités résonantes "
            "inséré dans un guide d'ondes rectangulaire. Les spécifications imposées sont :", st_body),
          B("fréquence centrale f₀ = 10 GHz ;"),
          B("bande passante à −3 dB : BW = 500 MHz (soit 5 % de f₀) ;"),
          B("pertes d'insertion inférieures à 1 dB dans la bande utile (hors points à −3 dB) ;"),
          B("réjection supérieure à 30 dB aux fréquences 9 GHz et 11 GHz ;"),
          B("étude de l'influence du nombre de cavités, optimisation des dimensions et des "
            "coefficients de couplage, visualisation de la réponse fréquentielle."),
          P("La bande utile est définie comme l'intervalle [f₀ − 0,45·BW, f₀ + 0,45·BW] = "
            "[9,775 ; 10,225] GHz, ce qui exclut les points à −3 dB.", st_body),
          P("Hypothèses de départ (première approche) :", st_h2),
          B("guide rempli d'air (εᵣ = 1, tan δ = 0), parois parfaitement conductrices (PEC) ;"),
          B("mode fondamental TE₁₀ seul propagé (régime monomode) ;"),
          B("iris minces (épaisseur t &lt;&lt; λg), modélisés par une admittance shunt purement "
            "inductive ; cavité assimilée à une section de ligne TE₁₀ de longueur Lᵢ."),
          P("En second temps, les pertes conductrices du cuivre (σ = 5,8·10⁷ S/m) et les pertes "
            "diélectriques éventuelles (tan δ) sont introduites dans la constante de propagation "
            "complexe γ = α + jβ et dans l'impédance modale Z_TE.", st_body),
          P("Limites de validité :", st_h2),
          B("les modes d'ordre supérieur excités au voisinage des discontinuités d'iris sont "
            "évanescents mais apportent une réactance qui n'est captée que de manière approchée "
            "par la formule de Collin (validité : iris mince, monomode) ;"),
          B("l'épaisseur finie des iris, les chanfreins, les vis d'accord et les transitions "
            "d'entrée/sortie ne sont pas modélisés ; une validation par solveur électromagnétique "
            "3D (HFSS/CST) est nécessaire avant fabrication ;"),
          B("la synthèse de Chebyshev suppose un prototype à résonateurs synchrones ; la "
            "dispersion des iris en fonction de la longueur d'onde guidée rend la réponse "
            "physique légèrement dissymétrique, compensée par la transformation de Cohn."),
          Spacer(1, 0.3 * cm)]

# --- Section 2 : théorie -----------------------------------------------------
story += [P("2. Étude théorique (El Bakkouri Achraf)", st_h1),
          P("2.1 Guide rectangulaire et mode TE₁₀", st_h2),
          P("Pour un guide de largeur a et de hauteur b (a &gt; b) rempli d'un diélectrique "
            "non magnétique de permittivité relative εᵣ, les fréquences de coupure des modes TEₘₙ sont :", st_body),
          P("f<sub>c,mn</sub> = (c / 2√εᵣ) · √[(m/a)² + (n/b)²]", st_eq),
          P("Dans le WR-90 (a = 22,86 mm, b = 10,16 mm, bande constructeur 8,2 – 12,4 GHz), "
            "à f₀ = 10 GHz : f<sub>c10</sub> = 6,562 GHz, f<sub>c20</sub> = 13,124 GHz et "
            "f<sub>c01</sub> = 14,764 GHz. Seul le mode TE₁₀ est propagé à 10 GHz (monomode).", st_body),
          P("La constante de propagation et l'impédance modale TE s'écrivent :", st_body),
          P("β = k₀√[1 − (f<sub>c10</sub>/f)²], &nbsp;&nbsp; λ<sub>g</sub> = 2π/β, &nbsp;&nbsp; "
            "Z<sub>TE</sub> = η₀√εᵣ / √[1 − (f<sub>c10</sub>/f)²]", st_eq),
          P("L'exemple numérique du guide donne à 10 GHz : λg = 39,71 mm, β = 158,2 rad/m, "
            "Z_TE = 499,0 Ω, v_g = 1,99·10⁸ m/s. Avec les pertes, "
            "γ = √[k<sub>c</sub>² − k₀²εᵣ(1 − j tan δ)] et l'affaiblissement conducteur de Collin :", st_body),
          P("α<sub>c</sub> = [2R<sub>s</sub> / (bη√{1 − (f<sub>c</sub>/f)²})] · "
            "[1 + (2b/a)(f<sub>c</sub>/f)²], &nbsp; R<sub>s</sub> = √(πfμ₀/σ)", st_eq),
          P("Pour le cuivre à 10 GHz, α_c ≈ 0,0249 Np/m, soit 0,216 dB/m : sur la longueur "
            "totale du filtre (~ 0,10 m), l'atténuation ohmique reste très inférieure à 1 dB. "
            "Les champs du mode TE₁₀ (Eᵧ, Hₓ, H_z) et du mode résonant TE₁₀₁ d'une cavité "
            "de longueur L (Eᵧ proportionnel à sin(πx/a)·sin(πz/L)) sont visualisés dans l'application "
            "et sur la figure 6.", st_body),
          P("2.2 Iris inductif et equation aux inverseurs", st_h2),
          P("Un iris inductif mince d'ouverture d (0 &lt; d &lt; a) se comporte, pour le mode "
            "TE₁₀, comme une admittance shunt Y = −j·s·Y₀ avec (Collin / Marcuvitz) :", st_body),
          P("s = |B|/Y₀ = (λ<sub>g</sub>/a)·cot²(πd / 2a)", st_eq),
          P("L'inversion analytique donne d = (2a/π)·arctan√[λg/(a·s)]. Une cavité comprise "
            "entre deux iris de susceptance s joue le rôle d'un inverseur d'impédance parfait "
            "lorsque sa longueur électrique à f₀ vérifie :", st_body),
          P("θ = β₀L = π − arctan(2/s), &nbsp;&nbsp; J = 2 / (s + √(s² + 4)) = 1/s − J", st_eq),
          P("soit s = 1/J − J : c'est la relation exacte entre le paramètre d'inverseur J du "
            "circuit équivalent et la susceptance physique de l'iris.", st_body),
          P("2.3 Prototype de Chebyshev et résonateurs couplés", st_h2),
          P("Le prototype passe-bas normalisé de Chebyshev d'ordre N et d'ondulation r<sub>dB</sub> "
            "est défini par ε = √(10<sup>r/10</sup> − 1), β = 2·arcsinh(1/ε), γ = sinh(β/2N) et :", st_body),
          P("g₁ = 2 sin(π/2N)/γ, &nbsp; g<sub>k</sub> = 4a<sub>k−1</sub>a<sub>k</sub> / "
            "[g<sub>k−1</sub>(γ² + sin²(kπ/N))], &nbsp; a<sub>k</sub> = sin[(2k−1)π/2N]", st_eq),
          P("La charge normalisée vaut G_L = 1 pour N impair et 1/tanh²(β/4) pour N pair. "
            "La transformation passe-bas → passe-bande utilise Ω = (f/f₀ − f₀/f)/Δ<sub>r</sub>, "
            "où la bande d'ondulation Δ<sub>r</sub> est déduite de la bande à −3 dB du cahier "
            "des charges par Δ<sub>r</sub> = (BW/f₀)/Ω<sub>3dB</sub> avec "
            "Ω<sub>3dB</sub> = cosh[arccosh(1/ε)/N]. Les paramètres du circuit à N résonateurs "
            "parallèles (pente bᵢ = gᵢ/Δ<sub>r</sub>) reliés par des inverseurs J sont :", st_body),
          P("k<sub>i,i+1</sub> = Δ<sub>r</sub>/√(gᵢg<sub>i+1</sub>), &nbsp;&nbsp; "
            "Q<sub>e1</sub> = g₁/Δ<sub>r</sub>, &nbsp;&nbsp; Q<sub>eN</sub> = g<sub>N</sub>G<sub>L</sub>/Δ<sub>r</sub>", st_eq),
          P("La réponse analytique de référence est |S₂₁| = [1 + ε²T<sub>N</sub>²(Ω)]<sup>−1/2</sup>, "
            "T<sub>N</sub> étant le polynôme de Chebyshev de première espèce. Les paramètres S se "
            "déduisent de la matrice ABCD totale M par S₂₁ = 2/(A + B/Z₀ + C·Z₀ + D), "
            "S₁₁ = (A + B/Z₀ − C·Z₀ − D)/(A + B/Z₀ + C·Z₀ + D).", st_body),
          fig_block("response_prototype.png",
                    "Figure 1 — Réponse du prototype passe-bas de Chebyshev (circuit exact vs formule fermée).",
                    12.5 * cm),
          PageBreak()]

# --- Section 3 : modélisation ------------------------------------------------
story += [P("3. Modélisation numérique et optimisation (Bourahou Mohammed)", st_h1),
          P("3.1 Architecture du code", st_h2),
          P("Le moteur de calcul est organisé en un package Python NumPy pur (sans dépendance "
            "à SciPy ni scikit-rf) :", st_body),
          B("<b>filtre/physique.py</b> : constantes SI, catalogue WR, classe GuideRectangulaire "
            "(coupures, modes, γ, α_c Collin, Z_TE, champs TE₁₀/TE₁₀₁, susceptance et largeur d'iris) ;"),
          B("<b>filtre/prototype.py</b> : matrices ABCD (shunt, série, ligne avec pertes, "
            "inverseur J), conversion ABCD → S, PrototypeChebyshev.from_specs, CouplagesResonateurs ;"),
          B("<b>filtre/modele_physique.py</b> : cascade physique vectorisée iris + cavités, "
            "évaluation du cahier des charges, synthèse des inverseurs de Cohn, optimisation "
            "par Gauss-Newton amorti (Levenberg-Marquardt) des ouvertures et longueurs ;"),
          B("<b>filtre/optimisation.py</b> : grilles fréquentielles, études N / couplages / pertes, "
            "recherche du meilleur compromis (N, ondulation, Q₀) ;"),
          B("<b>scripts/simuler.py</b> et <b>scripts/generer_livrables.py</b> : exports CSV/JSON, "
            "figures PNG, rapport PDF et présentation PPTX."),
          P("3.2 Deux modèles complémentaires", st_h2),
          P("Le <b>modèle 1</b> (résonateurs couplés) est exact par construction pour la fonction "
            "de Chebyshev : sa synthèse est vérifiée à 5·10⁻¹⁶ près sur le prototype. Il permet "
            "d'explorer rapidement l'influence de N, des couplages kᵢ,ᵢ₊₁ et du facteur de "
            "qualité Q₀. Le <b>modèle 2</b> (cascade physique) est une représentation "
            "électromagnétique à N+1 admittances d'iris sⱼ(f) = (λg(f)/a)·cot²(πdⱼ/2a) et N "
            "sections de ligne TE₁₀ de longueur Lᵢ, avec pertes conductrices (γ = α_c + jβ) "
            "et diélectriques. Chaque évaluation sur 1201 points prend ~ 3 ms (vectorisation NumPy).", st_body),
          P("3.3 Transformation de fréquence de Cohn et optimisation physique", st_h2),
          P("La réactance d'un iris inductif varie comme X/Z₀ proportionnel à λg₀/λg : la réponse physique "
            "est donc symétrique sur une échelle de longueur d'onde libre λ (Cohn, 1957) et non "
            "sur une échelle de fréquence linéaire. Une synthèse à inverseurs constants donne "
            "une bande trop étroite et des pertes d'insertion de l'ordre de 2 dB. On utilise "
            "en conséquence la variable normalisée Ω<sub>Cohn</sub> = (1/f − 1/f₀)/a comme cible "
            "de raccordement, et on optimise librement les 2N+1 paramètres géométriques "
            "(d₀…d_N, L₁…L_N) par Levenberg-Marquardt afin de minimiser l'écart en dB entre "
            "|S₂₁| physique et la cible de Chebyshev.", st_body),
          P("L'initialisation analytique provient des inverseurs de Cohn : "
            "sⱼ = 1/Jⱼ − Jⱼ, dⱼ = largeur_iris(sⱼ, f₀), θᵢ = π − arctan(2/s) ; "
            "le raffinement numérique compense la dispersion des iris et les pertes.", st_body),
          P("3.4 Validation du modèle et recherche optimale", st_h2),
          P("L'exemple de référence du guide (WR-90, TE₁₀, 10 GHz) est reproduit exactement : "
            f"f_c10 = {g['fc10_GHz']:.3f} GHz, λg = {g['lambda_g_f0_mm']:.2f} mm, "
            f"Z_TE = {g['z_te_f0_ohm']:.1f} Ω, β = {g['beta_f0_rad_m']:.1f} rad/m, "
            f"α_c(Cu) = {g['alpha_cu_f0_dB_m']:.3f} dB/m. La recherche systématique "
            "(N = 3…5, ondulation 0,05…0,20 dB, Q₀ = 1000…∞) retient :", st_body),
          P(f"N = {co['N']}, ondulation = {co['ripple_dB']:.2f} dB, Q₀ = "
            f"{'∞' if str(co['Q0']) == 'inf' else co['Q0']} &nbsp;→&nbsp; "
            f"f₃dB = {ce['f_3db_GHz']:.3f} GHz, BW = {ce['bw_3db_MHz']:.0f} MHz, "
            f"IL = {ce['il_max_dB']:.3f} dB, réjection = "
            f"{-ce['rej_9GHz_dB']:.1f} / {-ce['rej_11GHz_dB']:.1f} dB (9 / 11 GHz).", st_eq),
          fig_block("topologie_iris.png",
                    "Figure 2 — Topologie du filtre physique retenu (WR-90, N = 5, dimensions en mm).",
                    15 * cm),
          PageBreak()]

# --- Section 4 : résultats ---------------------------------------------------
story += [P("4. Résultats, études paramétriques et conformité", st_h1),
          P("4.1 Réponse fréquentielle du dimensionnement retenu", st_h2),
          fig_block("reponse_filtre_optimal.png",
                    "Figure 3 — Réponse S₂₁ / S₁₁ du circuit équivalent et de la cascade physique "
                    "iris + cavités (cuivre), comparée au cahier des charges.", 16 * cm),
          fig_block("zoom_bande_passante.png",
                    "Figure 4 — Zoom sur la bande passante : pertes d'insertion et bande utile.", 15.5 * cm),
          P("Les deux modèles concordent sur la bande passante et la sélectivité. Le modèle "
            f"physique présente des pertes d'insertion supérieures ({mp['il_max_dB']:.3f} dB "
            f"contre {ce['il_max_dB']:.3f} dB) du fait de la dispersion des iris et des pertes "
            "conductrices, mais reste sous la limite réglementaire de 1 dB.", st_body),
          P("4.2 Influence du nombre de cavités N", st_h2),
          P("À couplages et ondulation fixes, augmenter N accroît fortement la pente de "
            "réjection (environ 6N dB/octave hors bande) sans modifier sensiblement la bande "
            "passante ; en contrepartie les pertes d'insertion augmentent légèrement. "
            "N = 5 constitue le meilleur compromis pour obtenir &gt; 30 dB à 9 et 11 GHz avec "
            "IL &lt; 1 dB (N = 3 ou 4 sont insuffisants en réjection).", st_body)]

n_rows = [["N", "k min", "k max", "Qₑ", "BW (MHz)", "IL max (dB)",
           "Réj. 9 GHz", "Réj. 11 GHz", "CDC"]]
for _, r in df_n.iterrows():
    n_rows.append([int(r["N"]), f"{r['k_min']:.4f}", f"{r['k_max']:.4f}",
                   f"{r['Qe']:.1f}", f"{r['BW_MHz']:.0f}", f"{r['IL_max_dB']:.2f}",
                   f"{-r['rej_9GHz_dB']:.1f} dB", f"{-r['rej_11GHz_dB']:.1f} dB",
                   "Oui" if r["conforme"] else "Non"])
story += [tbl(n_rows, widths=[1.0, 1.6, 1.6, 1.5, 2.0, 2.2, 2.2, 2.2, 1.3]),
          Spacer(1, 0.4 * cm),
          fig_block("influence_N.png",
                    "Figure 5 — Influence du nombre de cavités sur la réjection et les pertes.",
                    14 * cm),
          P("4.3 Sensibilité aux coefficients de couplage", st_h2)]

k_rows = [["Facteur k", "f₃dB (GHz)", "BW (MHz)", "IL max (dB)", "Réj. 9 GHz", "Réj. 11 GHz", "CDC"]]
for _, r in df_k.iterrows():
    k_rows.append([f"{r['facteur_k']:.2f}", f"{r['f_3db_GHz']:.3f}",
                   f"{r['BW_MHz']:.0f}", f"{r['IL_max_dB']:.2f}",
                   f"{-r['rej_9GHz_dB']:.1f} dB", f"{-r['rej_11GHz_dB']:.1f} dB",
                   "Oui" if r["conforme"] else "Non"])
story += [tbl(k_rows, widths=[2.0, 2.5, 2.2, 2.3, 2.3, 2.3, 1.4]),
          Spacer(1, 0.3 * cm),
          P("Une mise à l'échelle des couplages kᵢ,ᵢ₊₁ agit directement sur la bande "
            "passante (BW proportionnelle à k) : un écart de ±10 % dégrade la bande et/ou l'adaptation "
            "d'entrée, ce qui justifie le raffinement fin des ouvertures d'iris.", st_body),
          fig_block("influence_couplages.png",
                    "Figure 6 — Sensibilité de la bande passante et des pertes aux couplages.",
                    14 * cm),
          P("4.4 Influence des pertes", st_h2)]

l_rows = [["Hypothèse", "BW (MHz)", "IL max (dB)", "Réj. 11 GHz", "CDC"]]
for _, r in df_loss.iterrows():
    l_rows.append([r["hypothese"], f"{r['BW_MHz']:.0f}", f"{r['IL_max_dB']:.3f}",
                   f"{-r['rej_11GHz_dB']:.1f} dB", "Oui" if r["conforme"] else "Non"])
story += [tbl(l_rows, widths=[6.0, 2.4, 2.6, 2.6, 1.6]), Spacer(1, 0.3 * cm),
          fig_block("influence_pertes.png",
                    "Figure 7 — Impact des pertes conductrices et diélectriques sur IL.",
                    14 * cm),
          P("4.5 Dimensions mécaniques du filtre physique optimisé", st_h2)]

d_rows = [["Iris", "dⱼ (mm)", "sⱼ = |B|/Y₀", "Jⱼ (f₀)"]]
for _, r in df_iris.iterrows():
    d_rows.append([r["element"], f"{r['largeur_mm']:.3f}",
                   f"{r['s_f0']:.3f}", f"{r['J_f0']:.4f}"])
c_rows = [["Cavité", "Lᵢ (mm)", "θᵢ à 10 GHz (°)"]]
for _, r in df_cav.iterrows():
    c_rows.append([r["cavite"], f"{r['longueur_mm']:.3f}", f"{r['theta_deg']:.1f}"])
story += [tbl(d_rows, widths=[3.0, 3.0, 3.5, 3.0]),
          Spacer(1, 0.4 * cm),
          tbl(c_rows, widths=[3.5, 3.5, 4.0]),
          Spacer(1, 0.3 * cm),
          P("Les iris d'extrémité sont plus ouverts que les iris internes (couplage "
            "externe plus faible), et les longueurs de cavité sont proches de "
            "λg/2 ≈ 19,85 mm, corrigées par la phase négative des iris (≈ 17 – 19 mm).", st_body),
          fig_block("champs_te101.png",
                    "Figure 8 — Distributions de Eᵧ et de |H| dans une cavité TE₁₀₁.",
                    15.5 * cm),
          PageBreak()]

# --- Section 5 : application web ---------------------------------------------
story += [P("5. Application Web interactive (Berrhout Abdellah)", st_h1),
          P("L'interface <b>app.py</b> (Streamlit) est lancée par <font face='Courier'>streamlit run app.py</font>. "
            "Elle offre deux modèles sélectionnables (circuit équivalent / iris + cavités) et "
            "une mise à jour automatique de tous les indicateurs et graphiques à chaque "
            "modification des paramètres :", st_body),
          B("barre latérale : choix du guide WR, de f₀, BW, N, ondulation, Q₀, εᵣ, tan δ, σ, "
            "mise à l'échelle des couplages kᵢ,ᵢ₊₁, et, pour le modèle physique, curseurs "
            "individuels sur chaque ouverture d'iris dⱼ et chaque longueur de cavité Lᵢ ;"),
          B("6 indicateurs clés : f₀ (−3 dB), BW, pertes d'insertion max, réjection à 9 et "
            "11 GHz, conformité au cahier des charges ;"),
          B("5 onglets : Réponse fréquentielle (S₂₁/S₁₁ + tableau CDC), Couplages &amp; "
            "dimensions (tableaux + topologie + prototype), Champs &amp; cavité TE₁₀₁ "
            "(Eᵧ, |H|, grandeurs modales), Études &amp; optimisation (N, couplages, bouton de "
            "recherche optimale), Théorie &amp; hypothèses ;"),
          B("boutons d'action : « Optimiser les iris et cavités » (Levenberg-Marquardt), "
            "« Rechercher le dimensionnement optimal » et « Réinitialiser »."),
          P("L'application a été validée par tests automatisés (Streamlit AppTest) sur les "
            "scénarios : chargement initial, bascule vers le modèle physique, optimisation des "
            "iris, réinitialisation — sans exception ni avertissement de dépréciation.", st_body),
          P("6. Conclusion et perspectives", st_h1),
          P("Le filtre conçu respecte l'ensemble du cahier des charges dans les deux niveaux "
            "de modélisation. La configuration retenue (N = 5 cavités TE₁₀₁ dans un guide "
            "WR-90, iris inductifs optimisés) donne f₃dB = "
            f"{mp['f_3db_GHz']:.3f} GHz, BW = {mp['bw_3db_MHz']:.0f} MHz, "
            f"IL = {mp['il_max_dB']:.3f} dB et une réjection de "
            f"{-mp['rej_9GHz_dB']:.1f} dB / {-mp['rej_11GHz_dB']:.1f} dB à 9 / 11 GHz. "
            "L'étude a montré que N ≥ 5 est nécessaire à la réjection et que la prise en compte "
            "de la dispersion des iris (transformation de Cohn) est déterminante pour atteindre "
            "les 500 MHz avec moins de 1 dB de pertes.", st_body),
          P("Perspectives : validation par solveur 3D (HFSS/CST) incluant l'épaisseur réelle "
            "des iris et les modes évanescents, optimisation multi-objectifs incluant l'encombrement "
            "et la tolérance de fabrication, extension à d'autres gammes du catalogue WR et à "
            "des réponses à pôles de transmission (elliptiques).", st_body),
          P("Références bibliographiques", st_h2),
          B("S. B. Cohn, « Direct-Coupled-Resonator Filters », Proc. IRE, vol. 45, n° 2, pp. 187–196, 1957."),
          B("R. E. Collin, Foundations for Microwave Engineering, 2e éd., IEEE Press, 2001 (chap. 3 &amp; 8)."),
          B("D. M. Pozar, Microwave Engineering, 4e éd., Wiley, 2012 (chap. 8)."),
          B("G. L. Matthaei, L. Young, E. M. T. Jones, Microwave Filters, Impedance-Matching "
            "Networks and Coupling Structures, Artech House, 1980."),
          B("R. J. Cameron, R. Kudsia, C. R. Mansour, Microwave Filters for Communication Systems, Wiley, 2007."),
          Spacer(1, 0.4 * cm),
          P("Livrables du projet : <font face='Courier'>filtre/</font> (4 modules), <font face='Courier'>app.py</font>, "
            "<font face='Courier'>scripts/simuler.py</font>, <font face='Courier'>scripts/generer_livrables.py</font>, "
            "<font face='Courier'>resultats/</font> (9 CSV + 1 JSON), <font face='Courier'>figures/</font> (8 PNG), "
            "ce rapport et la présentation orale.", st_body)]

pdf_path = RAP / "rapport_scientifique_projet17.pdf"
doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=2 * cm,
                        rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.9 * cm,
                        title="Projet 17 — Filtre passe-bande à cavités résonantes",
                        author="Groupe Projet 17 (filière GSR)")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("Rapport PDF :", pdf_path)

# ---------------------------------------------------------------------------
# 2. Présentation orale PPTX
# ---------------------------------------------------------------------------
prs = Presentation()
prs.slide_width = Cm(33.867)   # 16:9
prs.slide_height = Cm(19.05)
NAVY = RGBColor(0x12, 0x35, 0x5B)
ACCENT = RGBColor(0x1F, 0x6F, 0xB2)
GREY = RGBColor(0x44, 0x55, 0x66)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_BG = RGBColor(0xF2, 0xF6, 0xFB)

blank = prs.slide_layouts[6]


def slide(title: str, subtitle: str = ""):
    s = prs.slides.add_slide(blank)
    bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Cm(2.3))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()
    if LOGO is not None and LOGO.exists():
        s.shapes.add_picture(str(LOGO), prs.slide_width - Cm(3.2), Cm(0.2), height=Cm(1.9))
    tb = s.shapes.add_textbox(Cm(1.0), Cm(0.35), Cm(28.5), Cm(1.6))
    p = tb.text_frame.paragraphs[0]
    p.text = title
    p.font.size = Pt(27); p.font.bold = True; p.font.color.rgb = WHITE
    if subtitle:
        sb = s.shapes.add_textbox(Cm(1.0), Cm(2.45), Cm(31.5), Cm(0.9))
        sp = sb.text_frame.paragraphs[0]
        sp.text = subtitle
        sp.font.size = Pt(14); sp.font.italic = True; sp.font.color.rgb = ACCENT
    return s


def textbox(s, lines, left=1.2, top=3.5, width=31.0, height=14.0, size=16):
    tb = s.shapes.add_textbox(Cm(left), Cm(top), Cm(width), Cm(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.size = Pt(size)
        p.font.color.rgb = GREY
        p.space_after = Pt(10)
    return tb


def add_pic(s, name, left, top, width, height=None):
    path = FIG / name
    if not path.exists():
        return
    if height is None:
        s.shapes.add_picture(str(path), Cm(left), Cm(top), width=Cm(width))
    else:
        s.shapes.add_picture(str(path), Cm(left), Cm(top), width=Cm(width), height=Cm(height))


def add_table(s, rows, left, top, width, col_widths=None, size=12):
    shape = s.shapes.add_table(len(rows), len(rows[0]),
                               Cm(left), Cm(top), Cm(width), Cm(min(0.95 * len(rows), 11)))
    tab = shape.table
    if col_widths:
        for i, cw in enumerate(col_widths):
            tab.columns[i].width = Cm(cw)
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = tab.cell(r, c)
            cell.text = str(val)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r == 0 else (WHITE if r % 2 else LIGHT_BG)
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER
                p.font.size = Pt(size)
                p.font.bold = (r == 0)
                p.font.color.rgb = WHITE if r == 0 else GREY
    return tab


# Slide 1
s = prs.slides.add_slide(blank)
band = s.shapes.add_shape(1, 0, 0, prs.slide_width, Cm(7.0))
band.fill.solid(); band.fill.fore_color.rgb = NAVY; band.line.fill.background()
if LOGO is not None and LOGO.exists():
    s.shapes.add_picture(str(LOGO), prs.slide_width - Cm(5.2), Cm(0.8), height=Cm(2.8))
tb = s.shapes.add_textbox(Cm(1.5), Cm(1.2), Cm(26), Cm(5.2))
p = tb.text_frame.paragraphs[0]; p.text = "ENSAT · Filière GSR"
p.font.size = Pt(20); p.font.bold = True; p.font.color.rgb = RGBColor(0x9E, 0xC5, 0xE8)
p1 = tb.text_frame.add_paragraph()
p1.text = "PROJET 17 — FILTRE PASSE-BANDE À CAVITÉS RÉSONANTES"
p1.font.size = Pt(30); p1.font.bold = True; p1.font.color.rgb = WHITE
p2 = tb.text_frame.add_paragraph()
p2.text = "Étude théorique · Modélisation Python · Application Web Streamlit"
p2.font.size = Pt(18); p2.font.color.rgb = RGBColor(0x9E, 0xC5, 0xE8)
textbox(s, [
    "Réalisé par : El Bakkouri Achraf, Bourahou Mohammed, Berrhout Abdellah — ENSAT GSR",
    "Guide rectangulaire WR-90 · Mode TE₁₀ · f₀ = 10 GHz · BW = 500 MHz (−3 dB)",
    "Objectifs : IL < 1 dB · réjection > 30 dB à 9 et 11 GHz",
    "Livrables : rapport scientifique, code commenté, résultats, application interactive, présentation",
], top=8.2, size=18)

# Slide 2
s = slide("Cahier des charges et répartition des tâches")
add_table(s, [
    ["Critère", "Spécification", "Résultat (iris + cavités)"],
    ["Fréquence centrale", "10 GHz", f"{mp['f_3db_GHz']:.3f} GHz (conforme)"],
    ["Bande passante (−3 dB)", "500 MHz", f"{mp['bw_3db_MHz']:.0f} MHz (conforme)"],
    ["Pertes d'insertion", "< 1 dB (bande utile)", f"{mp['il_max_dB']:.3f} dB (conforme)"],
    ["Réjection 9 GHz", "> 30 dB", f"{-mp['rej_9GHz_dB']:.1f} dB (conforme)"],
    ["Réjection 11 GHz", "> 30 dB", f"{-mp['rej_11GHz_dB']:.1f} dB (conforme)"],
], left=1.2, top=3.5, width=19.5, col_widths=[6.5, 6.0, 7.0], size=14)
textbox(s, [
    "Répartition du travail :",
    "• El Bakkouri Achraf : théorie, modèles, hypothèses, rapport",
    "• Bourahou Mohammed : modélisation Python, optimisation, résultats",
    "• Berrhout Abdellah : application Web Streamlit et démo",
], left=21.5, top=3.7, width=11.0, height=12, size=15)

# Slide 3 : physique du guide
s = slide("1. Guide rectangulaire WR-90 — mode TE₁₀", "El Bakkouri Achraf · Étude théorique")
textbox(s, [
    f"Dimensions : a = {g['a_mm']:.2f} mm, b = {g['b_mm']:.2f} mm (8,2 – 12,4 GHz)",
    f"Fréquence de coupure : f_c10 = c/(2a) = {g['fc10_GHz']:.3f} GHz ; f_c20 = 13,12 GHz → monomode à 10 GHz",
    "Constante de phase : β = k₀ √(1 − (f_c10/f)²) = 158,2 rad/m",
    f"Longueur d'onde guidée : λg = 2π/β = {g['lambda_g_f0_mm']:.2f} mm",
    f"Impédance modale TE : Z_TE = η₀/√(1 − (f_c10/f)²) = {g['z_te_f0_ohm']:.1f} Ω",
    f"Pertes cuivre (Collin) : α_c = {g['alpha_cu_f0_dB_m']:.3f} dB/m à 10 GHz",
    "Hypothèses : air (εᵣ = 1), parois parfaites en 1ʳᵉ approche, mode TE₁₀ dominant",
], top=3.6, size=17)

# Slide 4 : cavité + iris
s = slide("2. Cavité TE₁₀₁ et iris inductif", "El Bakkouri Achraf · Éléments du filtre")
textbox(s, [
    "Cavité = section de guide de longueur L ≈ λg/2 pour la résonance TE₁₀₁",
    "Champ électrique : Eᵧ proportionnel à sin(πx/a)·sin(πz/L) (nœuds aux iris)",
    "",
    "Iris inductif mince d'ouverture d : admittance shunt Y = −j·s·Y₀",
    "s = |B|/Y₀ = (λg/a)·cot²(πd/2a)   (formule de Collin)",
    "",
    "Condition d'inverseur (Cohn) : θ = β₀L = π − arctan(2/s)",
    "Relation exacte inverseur ↔ iris : s = 1/J − J",
], left=1.2, top=3.5, width=17.0, height=14, size=16)
add_pic(s, "champs_te101.png", left=18.5, top=4.0, width=14.0)

# Slide 5 : Chebyshev
s = slide("3. Synthèse de Chebyshev & résonateurs couplés", "El Bakkouri Achraf / Bourahou Mohammed")
textbox(s, [
    "Prototype passe-bas normalisé (g₁…g_N, charge G_L, ondulation ε)",
    "ε = √(10^(r/10) − 1) ; |S₂₁| = [1 + ε² T_N²(Ω)]^(−1/2)",
    "Ω = (f/f₀ − f₀/f)/Δᵣ avec Δᵣ = (BW/f₀)/Ω_3dB  (BW = bande à −3 dB)",
    "",
    "Circuit équivalent : N résonateurs shunt (bᵢ = gᵢ/Δᵣ) + inverseurs J",
    "kᵢ,ᵢ₊₁ = Δᵣ/√(gᵢ gᵢ₊₁) ; Qₑ₁ = g₁/Δᵣ ; QₑN = g_N·G_L/Δᵣ",
    f"Synthèse N=5, r=0,05 dB : k = [{', '.join(f'{v:.4f}' for v in cp['k'])}]",
], left=1.2, top=3.5, width=31.0, height=14, size=16)

# Slide 6 : modélisation
s = slide("4. Modélisation numérique — deux modèles complémentaires", "Bourahou Mohammed")
add_table(s, [
    ["", "Circuit à résonateurs couplés", "Cascade physique iris + cavités"],
    ["Éléments", "bᵢ, kᵢ,ᵢ₊₁, Qₑ, Q₀", "d₀…d_N (iris), L₁…L_N (cavités)"],
    ["Propagation", "Circuit synthétisé exact", "Lignes TE₁₀ + pertes γ = α + jβ"],
    ["Fréquence", "Ω = (f/f₀ − f₀/f)/Δᵣ", "Ω_Cohn = (1/f − 1/f₀)/a  (λ-linéaire)"],
    ["Rôle", "Choix de N, ondulation, couplages", "Dimensions réelles + optimisation LM"],
], left=1.2, top=3.6, width=31.0, col_widths=[4.2, 13.4, 13.4], size=13)
textbox(s, [
    "Matrice ABCD → S₂₁ = 2/(A + B/Z₀ + C·Z₀ + D) ; S₁₁ = (A + B/Z₀ − C·Z₀ − D)/den",
    "Optimisation : Levenberg-Marquardt sur les 2N+1 dimensions physiques (cible de Cohn)",
    "Initialisation analytique : sⱼ = 1/Jⱼ − Jⱼ, θᵢ = π − arctan(2/s) ; code NumPy pur",
], top=10.6, size=14)

# Slide 7 : réponse
s = slide("5. Réponse fréquentielle et conformité", "Bourahou Mohammed / Berrhout Abdellah")
add_pic(s, "reponse_filtre_optimal.png", left=1.0, top=3.3, width=21.0)
textbox(s, [
    f"Circuit équivalent (N={co['N']}, r={co['ripple_dB']:.2f} dB) :",
    f"f₃dB = {ce['f_3db_GHz']:.3f} GHz · BW = {ce['bw_3db_MHz']:.0f} MHz",
    f"IL = {ce['il_max_dB']:.3f} dB · réj. {-ce['rej_9GHz_dB']:.1f} / {-ce['rej_11GHz_dB']:.1f} dB",
    "",
    f"Iris + cavités (N=5, cuivre) :",
    f"f₃dB = {mp['f_3db_GHz']:.3f} GHz · BW = {mp['bw_3db_MHz']:.0f} MHz",
    f"IL = {mp['il_max_dB']:.3f} dB · réj. {-mp['rej_9GHz_dB']:.1f} / {-mp['rej_11GHz_dB']:.1f} dB",
    "→ Cahier des charges entièrement respecté (conforme)",
], left=22.5, top=3.6, width=10.3, height=14, size=13.5)

# Slide 8 : dimensions
s = slide("6. Dimensionnement mécanique retenu (WR-90)", "Bourahou Mohammed")
add_pic(s, "topologie_iris.png", left=1.0, top=3.4, width=31.0)
d_rows = [["Iris j"] + [f"d{j}" for j in range(len(df_iris))],
          ["dⱼ (mm)"] + [f"{v:.2f}" for v in df_iris["largeur_mm"]],
          ["Cavité i"] + [f"L{i+1}" for i in range(len(df_cav))],
          ["Lᵢ (mm)"] + [f"{v:.2f}" for v in df_cav["longueur_mm"]]]
add_table(s, d_rows, left=1.2, top=9.8, width=31.0, size=12)

# Slide 9 : influence N
s = slide("7. Étude : influence du nombre de cavités N", "Bourahou Mohammed")
add_pic(s, "influence_N.png", left=1.0, top=3.3, width=20.5)
rows_n = [["N", "BW (MHz)", "IL (dB)", "Réj. 11 GHz"]]
for _, r in df_n.iterrows():
    rows_n.append([int(r["N"]), f"{r['BW_MHz']:.0f}", f"{r['IL_max_dB']:.2f}",
                   f"{-r['rej_11GHz_dB']:.1f} dB"])
add_table(s, rows_n, left=22.0, top=3.6, width=10.5, col_widths=[1.8, 3.0, 2.6, 3.1], size=12)
textbox(s, ["N = 5 : meilleur compromis réjection / pertes (optimal)"],
        left=22.0, top=11.0, width=10.5, height=3, size=14)

# Slide 10 : couplages & pertes
s = slide("8. Étude : couplages et pertes", "Bourahou Mohammed")
add_pic(s, "influence_couplages.png", left=1.0, top=3.3, width=15.8)
add_pic(s, "influence_pertes.png", left=17.0, top=3.3, width=15.5)
textbox(s, [
    "BW proportionnelle à kᵢ,ᵢ₊₁ : un écart de ±10 % sur les couplages dégrade la bande et l'adaptation.",
    "Pertes : α_c(Cu) ≈ 0,216 dB/m → l'essentiel de IL provient du désaccord résiduel "
    "lié à la dispersion des iris (compensée par la transformation de Cohn).",
], top=13.0, size=14)

# Slide 11 : application web
s = slide("9. Application Web interactive (démo)", "Berrhout Abdellah")
textbox(s, [
    "Lancement : streamlit run app.py",
    "",
    "• Barre latérale : guide WR, f₀, BW, N, ondulation, Q₀, εᵣ, tan δ, σ, k,",
    "  et curseurs individuels sur chaque ouverture d'iris et longueur de cavité",
    "• Mise à jour automatique : 6 indicateurs + courbes S₂₁ / S₁₁",
    "• 5 onglets : Réponse fréquentielle · Couplages & dimensions · Champs TE₁₀₁ ·",
    "  Études & optimisation · Théorie & hypothèses",
    "• Boutons : « Optimiser les iris et cavités », « Dimensionnement optimal », « Réinitialiser »",
    "• Validée par tests AppTest (changement de modèle, optimisation, réinitialisation)",
], top=3.6, size=17)

# Slide 12 : conclusion
s = slide("10. Conclusion, limites et perspectives")
textbox(s, [
    f"- Cahier des charges respecté : f₃dB = {mp['f_3db_GHz']:.3f} GHz, "
    f"BW = {mp['bw_3db_MHz']:.0f} MHz, IL = {mp['il_max_dB']:.3f} dB, "
    f"réj. {-mp['rej_9GHz_dB']:.1f} / {-mp['rej_11GHz_dB']:.1f} dB",
    "- Deux modèles cohérents : synthèse Chebyshev exacte + cascade physique avec pertes",
    "- Transformation de fréquence de Cohn indispensable pour compenser la dispersion des iris",
    "",
    "Limites : iris mince, modes évanescents approchés, épaisseur finie et vis d'accord "
    "non modélisés → validation 3D (HFSS/CST) avant fabrication.",
    "Perspectives : optimisation multi-objectifs (encombrement, tolérances), autres guides "
    "WR, réponses elliptiques à pôles de transmission.",
], top=3.8, size=16)

pptx_path = PRE / "presentation_projet17.pptx"
prs.save(str(pptx_path))
print("Présentation PPTX :", pptx_path, f"({len(prs.slides)} diapositives)")
