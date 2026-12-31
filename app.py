"""Application Web interactive — Projet 17 : Filtre passe-bande à cavités résonantes.

Lancement :
    streamlit run app.py

Répartition du travail (groupe de 3) :
    El Bakkouri Achraf : étude théorique, modèles, hypothèses (onglet « Théorie ») ;
    Bourahou Mohammed  : moteur numérique dans `filtre/` (circuit à résonateurs couplés,
                         cascade physique iris + cavités, optimisation) ;
    Berrhout Abdellah  : interface Streamlit et intégration des résultats (ce fichier).
"""

from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))
from filtre import (
    CahierDesCharges, CouplagesResonateurs, FiltreIrisCavites,
    GUIDE_WR90, WR_GUIDES, GuideRectangulaire,
    conception_initiale, evaluer_cdc, etude_nombre_cavites,
    etude_couplages, optimiser_cahier_des_charges, optimiser_iris,
    simuler_couples, PrototypeChebyshev,
)

st.set_page_config(
    page_title="Simulateur — Filtre à cavités résonantes (Projet 17)",
    page_icon="📡",
    layout="wide",
)

# ---------------------------------------------------------------------------
# État de session et réinitialisation
# ---------------------------------------------------------------------------
# valeurs par défaut des widgets (passées directement aux widgets, sans écrire
# dans st.session_state pour éviter l'avertissement "created with a default value")
WIDGET_DEFAULTS = {
    "modele": "Résonateurs couplés (circuit équivalent)",
    "f0_ghz": 10.0,
    "bw_mhz": 500.0,
    "n_cav": 5,
    "ripple_db": 0.10,
    "er": 1.0,
    "tan_delta": 0.0,
    "k_scale": 1.0,
    "phase_deg": 45.0,
}

DEFAULTS = {
    "phys_iris": None,
    "phys_cav": None,
    "phys_opt_id": 0,
    "phys_opt_iris": None,
    "phys_opt_cav": None,
    "opt_resultat": None,
}


def reset_state():
    """Réinitialise les widgets (suppression des clés -> valeurs par défaut)."""
    for k in list(st.session_state):
        if (k.startswith("iris_") or k.startswith("cav_")
                or k in WIDGET_DEFAULTS or k == "phys_sig"):
            del st.session_state[k]
    for k, v in DEFAULTS.items():
        st.session_state[k] = v


if "init_done" not in st.session_state:
    reset_state()
    st.session_state["init_done"] = True


# ---------------------------------------------------------------------------
# Barre latérale : paramètres interactifs
# ---------------------------------------------------------------------------
st.sidebar.title("⚙️ Paramètres du filtre")
st.sidebar.caption("Toute modification met à jour les courbes et les indicateurs.")

modele = st.sidebar.radio(
    "Modèle de simulation",
    ["Résonateurs couplés (circuit équivalent)", "Iris + cavités (guide physique)"],
    key="modele",
)
guide_nom = st.sidebar.selectbox("Guide d'ondes", list(WR_GUIDES.keys()),
                                 index=list(WR_GUIDES.keys()).index("WR-90"), key="guide")
guide = GuideRectangulaire.depuis_catalogue(guide_nom)

st.sidebar.markdown("### Cahier des charges / synthèse")
f0_ghz = st.sidebar.slider("Fréquence centrale f₀ (GHz)", 8.0, 12.0, 10.0, 0.05, key="f0_ghz")
bw_mhz = st.sidebar.slider("Bande passante à −3 dB (MHz)", 100.0, 1000.0, 500.0, 10.0, key="bw_mhz")
n_cav = st.sidebar.slider("Nombre de cavités N", 2, 6, 5, 1, key="n_cav")
ripple_db = st.sidebar.slider("Ondulation de Chebyshev (dB)", 0.02, 0.5, 0.10, 0.01, key="ripple_db")
q0_choice = st.sidebar.selectbox(
    "Facteur de qualité non chargé Q₀ (pertes)",
    ["∞ (parois parfaites)", "10 000", "5 000", "2 000", "1 000", "500"],
    index=2,
)
q0 = np.inf if q0_choice.startswith("∞") else float(q0_choice.replace(" ", ""))

st.sidebar.markdown("### Matériaux")
er = st.sidebar.slider("Permittivité relative εᵣ", 1.0, 2.5, 1.0, 0.05, key="er")
tan_delta = st.sidebar.slider("Pertes diélectriques tan δ", 0.0, 0.01, 0.0, 0.0005,
                              format="%.4f", key="tan_delta")
sigma = st.sidebar.selectbox("Conductivité des parois σ (S/m)",
                             ["∞ (PEC)", "5.8e7 (cuivre)", "1.0e7", "1.0e6"],
                             index=1)
sigma_val = None if sigma.startswith("∞") else float(sigma.split(" ")[0])

st.sidebar.markdown("### Couplages et dimensions")
k_scale = st.sidebar.slider("Mise à l'échelle des couplages kᵢ,ᵢ₊₁", 0.70, 1.30,
                            1.00, 0.01, key="k_scale")

cdc = CahierDesCharges(f0=f0_ghz * 1e9, bw=bw_mhz * 1e6, ripple_db=ripple_db)
cpl = CouplagesResonateurs.from_specs(cdc.f0, cdc.bw, n_cav, ripple_db)

# État des dimensions physiques (synchro avec N / guide / f0 / optimisation)
opt_id = int(st.session_state.get("phys_opt_id", 0))
sig = (n_cav, guide_nom, round(f0_ghz, 2), round(bw_mhz, 1), round(ripple_db, 3), opt_id)
if st.session_state.get("phys_sig") != sig:
    for k in list(st.session_state):
        if k.startswith("iris_") or k.startswith("cav_"):
            del st.session_state[k]
    if (st.session_state.get("phys_opt_iris") is not None
            and st.session_state.get("phys_opt_sig") == sig):
        st.session_state["phys_iris"] = st.session_state["phys_opt_iris"]
        st.session_state["phys_cav"] = st.session_state["phys_opt_cav"]
    else:
        init = conception_initiale(n_cav, cdc.f0, cdc.bw, cdc, guide, sigma_val,
                                   optimiser=True)
        st.session_state["phys_iris"] = init.largeurs_iris * 1e3   # en mm
        st.session_state["phys_cav"] = init.longueurs_cavites * 1e3
    st.session_state["phys_sig"] = sig

d_iris = []
L_cav = []
if modele.startswith("Iris"):
    st.sidebar.caption("Ouvertures d'iris dⱼ et longueurs de cavité Lᵢ (mm)")
    for j in range(n_cav + 1):
        key = f"iris_{j}"
        d_iris.append(st.sidebar.slider(
            f"d{j} (mm)", 0.5, guide.a * 1e3 * 0.95,
            float(st.session_state.get(key, st.session_state["phys_iris"][j])),
            0.05, key=key))
    for i in range(n_cav):
        key = f"cav_{i}"
        L_cav.append(st.sidebar.slider(
            f"L{i + 1} (mm)", 2.0, 40.0,
            float(st.session_state.get(key, st.session_state["phys_cav"][i])),
            0.05, key=key))
    st.session_state["phys_iris"] = np.array(d_iris)
    st.session_state["phys_cav"] = np.array(L_cav)
    if st.sidebar.button("🔧 Optimiser les iris et cavités", width="stretch"):
        with st.spinner("Optimisation Gauss-Newton en cours…"):
            depart = FiltreIrisCavites(np.array(d_iris) * 1e-3,
                                       np.array(L_cav) * 1e-3, guide,
                                       sigma_val, er, tan_delta)
            opt, info = optimiser_iris(depart, cdc, symetrique=False, iterations=150)
        new_id = opt_id + 1
        new_sig = (n_cav, guide_nom, round(f0_ghz, 2), round(bw_mhz, 1),
                   round(ripple_db, 3), new_id)
        st.session_state["phys_opt_id"] = new_id
        st.session_state["phys_opt_iris"] = opt.largeurs_iris * 1e3
        st.session_state["phys_opt_cav"] = opt.longueurs_cavites * 1e3
        st.session_state["phys_opt_sig"] = new_sig
        st.session_state["phys_opt_info"] = info
        st.rerun()

st.sidebar.markdown("---")
if st.sidebar.button("🔄 Réinitialiser les paramètres", width="stretch"):
    reset_state()
    st.session_state["phys_sig"] = None
    st.rerun()

# ---------------------------------------------------------------------------
# Calcul de la réponse
# ---------------------------------------------------------------------------
f = np.unique(np.concatenate([
    np.linspace(cdc.f0 - 2.4e9, cdc.f0 + 2.4e9, 901),
    [9e9, 11e9, cdc.f0 - cdc.bw / 2, cdc.f0, cdc.f0 + cdc.bw / 2],
]))

if modele.startswith("Résonateurs"):
    res = simuler_couples(cdc, n_cav, ripple_db, q0, f,
                          couplages=k_scale * cpl.k)
    metrics = res["cdc"]
    largeurs_mm = None
    longueurs_mm = None
else:
    filtre_phys = FiltreIrisCavites(
        np.array(st.session_state["phys_iris"]) * 1e-3,
        np.array(st.session_state["phys_cav"]) * 1e-3,
        guide, sigma_val, er, tan_delta,
    )
    res = filtre_phys.simuler(f)
    metrics = evaluer_cdc(res, cdc)
    largeurs_mm = filtre_phys.largeurs_iris * 1e3
    longueurs_mm = filtre_phys.longueurs_cavites * 1e3

# ---------------------------------------------------------------------------
# En-tête et indicateurs clés
# ---------------------------------------------------------------------------
st.title("📡 Filtre passe-bande à cavités résonantes — Projet 17")
st.markdown(
    f"**{guide_nom}** · {n_cav} cavités · {modele} · "
    f"cible : f₀ = 10 GHz, BW = 500 MHz, IL < 1 dB, réjection > 30 dB à 9 et 11 GHz"
)

c1, c2, c3, c4, c5, c6 = st.columns(6)
rej9 = metrics["rejection_db"][9e9]
rej11 = metrics["rejection_db"][11e9]
c1.metric("f₀ (−3 dB)", f"{metrics['f_3db']/1e9:.3f} GHz" if np.isfinite(metrics["f_3db"]) else "—")
c2.metric("Bande passante", f"{metrics['bw_3db']/1e6:.0f} MHz" if np.isfinite(metrics["bw_3db"]) else "—")
c3.metric("Pertes insertion max", f"{metrics['il_max_db']:.2f} dB",
          delta="OK" if metrics["il_max_db"] < 1.0 else "> 1 dB",
          delta_color="normal" if metrics["il_max_db"] < 1.0 else "inverse")
c4.metric("Réjection à 9 GHz", f"{rej9:.1f} dB",
          delta="OK" if rej9 <= -30 else "< 30 dB",
          delta_color="normal" if rej9 <= -30 else "inverse")
c5.metric("Réjection à 11 GHz", f"{rej11:.1f} dB",
          delta="OK" if rej11 <= -30 else "< 30 dB",
          delta_color="normal" if rej11 <= -30 else "inverse")
c6.metric("Cahier des charges", "✅ Conforme" if metrics["conforme"] else "❌ Non conforme")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📈 Réponse fréquentielle", "🔗 Couplages & dimensions",
    "🌊 Champs & cavité TE₁₀₁", "🎯 Études & optimisation", "📘 Théorie & hypothèses",
])

# ---------------------------------------------------------------------------
# Onglet 1 : courbes S11 / S21
# ---------------------------------------------------------------------------
with tab1:
    fig, ax = plt.subplots(figsize=(11, 5))
    fg = f / 1e9
    ax.plot(fg, res["s21_db"], lw=2.2, color="#1f77b4", label="$S_{21}$ (transmission)")
    ax.plot(fg, res["s11_db"], lw=1.6, color="#d62728", alpha=0.85, label="$S_{11}$ (réflexion)")
    ax.axvspan((cdc.f0 - cdc.bw / 2) / 1e9, (cdc.f0 + cdc.bw / 2) / 1e9,
               color="#2ca02c", alpha=0.10, label="Bande cible (500 MHz)")
    for x, lab in [(9.0, "9 GHz"), (10.0, "10 GHz"), (11.0, "11 GHz")]:
        ax.axvline(x, color="grey", ls="--", lw=0.9)
        ax.text(x, ax.get_ylim()[1] if False else 2, lab, rotation=90,
                ha="right", va="bottom", fontsize=8, color="grey")
    ax.axhline(-3, color="black", ls=":", lw=1, label="−3 dB")
    ax.axhline(-30, color="purple", ls=":", lw=1, label="−30 dB (réjection)")
    ax.set_xlim(fg.min(), fg.max())
    ax.set_ylim(-90, 5)
    ax.set_xlabel("Fréquence (GHz)")
    ax.set_ylabel("Paramètres S (dB)")
    ax.set_title(f"Réponse fréquentielle — N = {n_cav} cavités, ondulation {ripple_db:.2f} dB")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower right", ncol=2, fontsize=9)
    st.pyplot(fig, clear_figure=True)

    st.markdown("#### Vérification du cahier des charges")
    tab_cdc = pd.DataFrame([
        {"Critère": "Fréquence centrale", "Objectif": "10 GHz",
         "Simulé": f"{metrics['f_3db']/1e9:.3f} GHz" if np.isfinite(metrics["f_3db"]) else "—",
         "Statut": "✅" if np.isfinite(metrics["f_3db"]) and abs(metrics["f_3db"] - 10e9) <= 25e6 else "❌"},
        {"Critère": "Bande passante (−3 dB)", "Objectif": "500 MHz",
         "Simulé": f"{metrics['bw_3db']/1e6:.0f} MHz" if np.isfinite(metrics["bw_3db"]) else "—",
         "Statut": "✅" if np.isfinite(metrics["bw_3db"]) and abs(metrics["bw_3db"] - 0.5e9) <= 50e6 else "❌"},
        {"Critère": "Pertes d'insertion (bande utile)", "Objectif": "< 1 dB",
         "Simulé": f"{metrics['il_max_db']:.2f} dB", "Statut": "✅" if metrics["il_max_db"] < 1 else "❌"},
        {"Critère": "Réjection à 9 GHz", "Objectif": "> 30 dB",
         "Simulé": f"{-rej9:.1f} dB", "Statut": "✅" if rej9 <= -30 else "❌"},
        {"Critère": "Réjection à 11 GHz", "Objectif": "> 30 dB",
         "Simulé": f"{-rej11:.1f} dB", "Statut": "✅" if rej11 <= -30 else "❌"},
    ])
    st.dataframe(tab_cdc, hide_index=True, width="stretch")

# ---------------------------------------------------------------------------
# Onglet 2 : couplages et dimensions
# ---------------------------------------------------------------------------
with tab2:
    col_a, col_b = st.columns([1.2, 1])
    with col_a:
        st.markdown("#### Paramètres du prototype et couplages")
        df_c = pd.DataFrame({
            "Résonateur": [f"i = {i+1}" for i in range(n_cav)],
            "$g_i$ (prototype)": np.round(cpl.prototype.g, 4),
            "$b_i = g_i/\\Delta_r$": np.round(cpl.b_slope, 2),
            "Cavité Lᵢ (mm)": (np.round(longueurs_mm, 3) if longueurs_mm is not None
                               else [None] * n_cav),
        })
        st.dataframe(df_c, hide_index=True, width="stretch")
        k_eff = k_scale * cpl.k
        df_k = pd.DataFrame({
            "Couplage": [f"k_{i+1},{i+2}" for i in range(n_cav - 1)],
            "$k_{i,i+1}$ (cible)": np.round(cpl.k, 5),
            "$k_{i,i+1}$ (appliqué)": np.round(k_eff, 5),
            "Iris dⱼ (mm)": (np.round(largeurs_mm[1:-1], 3)
                             if largeurs_mm is not None and len(largeurs_mm) == n_cav + 1
                             else [None] * (n_cav - 1)),
        })
        st.dataframe(df_k, hide_index=True, width="stretch")
        st.info(
            f"Facteurs de qualité externes : Qₑ₁ = {cpl.qe1:.1f}, QₑN = {cpl.qen:.1f}  |  "
            f"Bande d'ondulation Δᵣ = {cpl.delta*100:.2f} % (pour une bande −3 dB de "
            f"{bw_mhz:.0f} MHz)  |  ε = {cpl.prototype.epsilon:.4f}"
        )
    with col_b:
        st.markdown("#### Topologie du filtre")
        fig, ax = plt.subplots(figsize=(8, 2.6))
        h_box = 0.55
        for i in range(n_cav):
            x0 = i * 1.6 + 0.25
            ax.add_patch(plt.Rectangle((x0, 0.15), 1.1, h_box,
                                       facecolor="#dbeafe", edgecolor="#1f77b4", lw=1.5))
            ax.text(x0 + 0.55, 0.15 + h_box / 2, f"Cav. {i+1}\nTE₁₀₁",
                    ha="center", va="center", fontsize=9)
            if i < n_cav:
                xi = x0 + 1.1 + 0.125
                ax.plot([xi, xi], [0.0, 0.15 + h_box], color="#d62728", lw=3)
                ax.text(xi, 0.15 + h_box + 0.08, f"iris {i}",
                        ha="center", fontsize=8, color="#d62728")
        ax.plot([0, 0.25], [0.15 + h_box / 2] * 2, color="black", lw=2)
        ax.plot([(n_cav - 1) * 1.6 + 1.35, (n_cav - 1) * 1.6 + 1.6],
                [0.15 + h_box / 2] * 2, color="black", lw=2)
        ax.text(0.12, 0.15 + h_box / 2 + 0.12, "Accès 1", ha="center", fontsize=8)
        ax.text((n_cav - 1) * 1.6 + 1.48, 0.15 + h_box / 2 + 0.12, "Accès 2",
                ha="center", fontsize=8)
        ax.set_xlim(-0.15, (n_cav - 1) * 1.6 + 1.75)
        ax.set_ylim(-0.05, 1.1)
        ax.axis("off")
        st.pyplot(fig, clear_figure=True)

    # Courbe de référence prototype passe-bas
    proto = cpl.prototype
    om = np.linspace(0, 1.6, 300)
    fig, ax = plt.subplots(figsize=(6, 2.5))
    ax.plot(om, 20 * np.log10(np.maximum(proto.reponse_passe_bas(om), 1e-6)),
            label="Circuit prototype", lw=2)
    ax.plot(om, 20 * np.log10(np.maximum(proto.reponse_chebyshev_analytique(om), 1e-6)),
            "--", label="Chebyshev exact", lw=1.5)
    ax.set_xlabel("$\\Omega$ (fréquence normalisée)")
    ax.set_ylabel("$|S_{21}|$ (dB)")
    ax.set_ylim(-60, 2)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    st.pyplot(fig, clear_figure=True)

# ---------------------------------------------------------------------------
# Onglet 3 : champs électromagnétiques dans la cavité TE101
# ---------------------------------------------------------------------------
with tab3:
    phase_deg = st.slider("Phase temporelle (°)", 0.0, 360.0, 45.0, 5.0, key="phase_deg")
    p0 = guide.parametres(cdc.f0, er, tan_delta, sigma_val)
    s_moy = float(res["s_iris"][1:-1].mean()) if "s_iris" in res else 1.0
    L_res = guide.longueur_cavite_cohn(max(s_moy, 0.1), cdc.f0, er)
    if longueurs_mm is not None:
        L_res = float(np.mean(longueurs_mm)) * 1e-3
    x = np.linspace(0, guide.a, 100)
    z = np.linspace(0, L_res, 140)
    xx, zz = np.meshgrid(x, z)
    ch = guide.champs_te101(xx, zz, L_res, phase=np.deg2rad(phase_deg))
    f_ed = guide.champs_te10(xx, zz, cdc.f0, phase=np.deg2rad(phase_deg))

    col1, col2 = st.columns(2)
    with col1:
        fig, ax = plt.subplots(figsize=(7, 3.2))
        im = ax.pcolormesh(xx * 1e3, zz * 1e3, ch["Ey"].real,
                           cmap="RdBu_r", shading="auto")
        fig.colorbar(im, ax=ax, label="Re(Eᵧ) normalisé")
        ax.set_xlabel("x (mm)"); ax.set_ylabel("z (mm)")
        ax.set_title(f"Cavité TE₁₀₁ — champ électrique Eᵧ (L = {L_res*1e3:.2f} mm)")
        st.pyplot(fig, clear_figure=True)
    with col2:
        fig, ax = plt.subplots(figsize=(7, 3.2))
        mag = np.hypot(np.abs(ch["Hx"]), np.abs(ch["Hz"]))
        im = ax.pcolormesh(xx * 1e3, zz * 1e3, mag / mag.max(),
                           cmap="viridis", shading="auto")
        fig.colorbar(im, ax=ax, label="|H| / |H|max")
        ax.set_xlabel("x (mm)"); ax.set_ylabel("z (mm)")
        ax.set_title("Distribution du champ magnétique H (TE₁₀₁)")
        st.pyplot(fig, clear_figure=True)

    st.markdown("#### Grandeurs modales du guide à f₀")
    fc10 = guide.fc_te(1, 0, er)
    fc20 = guide.fc_te(2, 0, er)
    fc01 = guide.fc_te(0, 1, er)
    df_m = pd.DataFrame([
        {"Grandeur": "Fréquence de coupure TE₁₀", "Valeur": f"{fc10/1e9:.3f} GHz"},
        {"Grandeur": "Coupure TE₂₀ / TE₀₁", "Valeur": f"{fc20/1e9:.2f} / {fc01/1e9:.2f} GHz"},
        {"Grandeur": "Régime", "Valeur": "Monomode" if fc20 > cdc.f0 else "Multimode"},
        {"Grandeur": "Longueur d'onde guidée λg", "Valeur": f"{float(p0['lambda_g'])*1e3:.2f} mm"},
        {"Grandeur": "Constante de phase β", "Valeur": f"{float(p0['beta']):.1f} rad/m"},
        {"Grandeur": "Impédance modale Z_TE", "Valeur": f"{float(np.abs(p0['z_te'])):.1f} Ω"},
        {"Grandeur": "Affaiblissement conducteur αc (Cu)",
         "Valeur": f"{float(guide.alpha_conducteur(cdc.f0, er))*8.686:.3f} dB/m"},
        {"Grandeur": "Demi-longueur d'onde guidée", "Valeur": f"{float(p0['lambda_g'])*500:.2f} mm"},
    ])
    st.dataframe(df_m, hide_index=True, width="stretch")

# ---------------------------------------------------------------------------
# Onglet 4 : études paramétriques et optimisation
# ---------------------------------------------------------------------------
with tab4:
    st.markdown("#### Influence du nombre de cavités N")
    with st.spinner("Calcul de l'étude paramétrique…"):
        tab_n = etude_nombre_cavites(cdc, ns=(2, 3, 4, 5, 6),
                                     ripple_db=ripple_db, q0=q0)
    df_n = pd.DataFrame(tab_n)
    st.dataframe(df_n.round(3), hide_index=True, width="stretch")

    fig, ax1 = plt.subplots(figsize=(9, 3.3))
    ax1.plot(df_n["N"], -df_n["rej_11GHz_dB"], "o-", color="#1f77b4",
             label="Réjection à 11 GHz (dB)")
    ax1.axhline(30, color="purple", ls=":", label="Objectif 30 dB")
    ax1.set_xlabel("Nombre de cavités N")
    ax1.set_ylabel("Réjection à 11 GHz (dB)", color="#1f77b4")
    ax2 = ax1.twinx()
    ax2.plot(df_n["N"], df_n["IL_max_dB"], "s-", color="#d62728",
             label="Pertes d'insertion max (dB)")
    ax2.axhline(1.0, color="red", ls=":", label="Objectif 1 dB")
    ax2.set_ylabel("Pertes d'insertion (dB)", color="#d62728")
    ax1.grid(True, alpha=0.3)
    fig.tight_layout()
    st.pyplot(fig, clear_figure=True)

    st.markdown("#### Sensibilité aux coefficients de couplage")
    tab_k = etude_couplages(cdc, n=n_cav, ripple_db=ripple_db, q0=q0)
    st.dataframe(pd.DataFrame(tab_k).round(3), hide_index=True, width="stretch")

    st.markdown("#### Optimisation automatique au cahier des charges")
    if st.button("🚀 Rechercher le dimensionnement optimal (N, ondulation, Q₀)",
                 width="stretch"):
        with st.spinner("Recherche en cours…"):
            st.session_state["opt_resultat"] = optimiser_cahier_des_charges(cdc)
    if st.session_state.get("opt_resultat") is not None:
        opt = st.session_state["opt_resultat"]
        st.success(f"Configuration optimale : N = {opt['meilleur']['N']}, "
                   f"ondulation = {opt['meilleur']['ripple_dB']:.2f} dB, "
                   f"Q₀ = {opt['meilleur']['Q0']}")
        st.dataframe(pd.DataFrame([opt["meilleur"]]).round(3),
                     hide_index=True, width="stretch")
        ro = opt["response"]
        fig, ax = plt.subplots(figsize=(9, 3))
        ax.plot(f / 1e9, res["s21_db"], label="Avant optimisation (réglages actuels)")
        ax.plot(ro["f"] / 1e9, ro["s21_db"], label="Après optimisation", lw=2.2)
        ax.set_ylim(-90, 3)
        ax.set_xlabel("Fréquence (GHz)"); ax.set_ylabel("$S_{21}$ (dB)")
        ax.grid(True, alpha=0.3); ax.legend()
        st.pyplot(fig, clear_figure=True)

# ---------------------------------------------------------------------------
# Onglet 5 : théorie, hypothèses et limites
# ---------------------------------------------------------------------------
with tab5:
    st.markdown(r"""
    ### 1. Principe de fonctionnement
    Le filtre est constitué de **N cavités résonantes TE₁₀₁** couplées en cascade
    dans un guide rectangulaire (WR-90 : a = 22,86 mm, b = 10,16 mm) par des
    **iris inductifs** (ouvertures réduisant la largeur du guide). Chaque cavité
    stocke l'énergie à sa fréquence de résonance ; les iris assurent le transfert
    d'énergie entre cavités et avec les accès. Le couplage entre deux résonateurs
    identiques provoque un dédoublement des modes propres (symétrique / antisymétrique),
    dont l'écart fixe la largeur de bande.

    ### 2. Propagation dans le guide (mode TE₁₀, air, PEC)
    - Fréquence de coupure : $f_{c10} = \dfrac{c}{2a} = 6{,}56\ \text{GHz}$ (WR-90)
    - Constante de propagation : $\beta = k_0\sqrt{1-(f_{c10}/f)^2}$
    - Longueur d'onde guidée : $\lambda_g = 2\pi/\beta = \lambda_0/\sqrt{1-(f_{c10}/f)^2}$
    - Impédance modale TE : $Z_{TE} = \eta_0/\sqrt{1-(f_{c10}/f)^2}$
    - Résonance d'une cavité : $L \simeq \lambda_g(f_0)/2 \approx 19{,}85\ \text{mm}$ (corrigée par la phase des iris)

    ### 3. Iris inductif mince (Collin)
    $$s_j = \frac{|B_j|}{Y_0} = \frac{\lambda_g}{a}\cot^2\!\left(\frac{\pi d_j}{2a}\right),
    \qquad Y_{\text{iris}} = -j\,s_j\,Y_0$$
    $d_j$ est l'ouverture de l'iris. Une cascade de matrices ABCD caractérise
    chaque section (iris shunt + ligne de longueur $L_i$), puis
    $S_{11}, S_{21}$ en déduisent par rapport à $Z_{TE}(f)$.

    ### 4. Circuit équivalent à résonateurs couplés (synthèse de Chebyshev)
    Le prototype passe-bas normalisé $g_1,\dots,g_N$ (ondulation $\varepsilon$
    issue de $\varepsilon^2=10^{r_{\text{dB}}/10}-1$) est transformé en filtre
    passe-bande par $\Omega = \frac{1}{\Delta_r}\left(\frac{f}{f_0}-\frac{f_0}{f}\right)$,
    avec $\Delta_r = \dfrac{\mathrm{BW}_{-3\text{dB}}/f_0}{\cosh\!\left(\frac{1}{N}\operatorname{arccosh}(1/\varepsilon)\right)}$.
    Les paramètres physiques du circuit équivalent sont alors :
    $$b_i = \frac{g_i}{\Delta_r},\qquad
    k_{i,i+1} = \frac{\Delta_r}{\sqrt{g_i g_{i+1}}},\qquad
    Q_{e1} = \frac{g_1}{\Delta_r},\quad Q_{eN} = \frac{g_N g_{N+1}}{\Delta_r}$$
    et la réponse analytique de référence : $|S_{21}| = \left[1+\varepsilon^2 T_N^2(\Omega)\right]^{-1/2}$.

    ### 5. Pertes et limites de validité
    - **Hypothèses** : mode TE₁₀ dominant, iris minces ($t \ll \lambda_g$), parois
      parfaites en première approche, diélectrique isotrope non magnétique.
    - **Pertes** : $R_s=\sqrt{\pi f\mu_0/\sigma}$,
      $\alpha_c^{TE10} = \dfrac{2R_s}{b\eta\sqrt{1-(f_c/f)^2}}\left[1+\dfrac{2b}{a}(f_c/f)^2\right]$,
      et $\tan\delta$ ; traduites en facteur de qualité non chargé $Q_0$ dans le
      circuit équivalent.
    - **Limites** : les modes d'ordre supérieur excités au voisinage des iris
      (évanescents mais réactifs), l'épaisseur finie des iris et les ajustages
      mécaniques (vis de réglage, transformateurs d'adaptation en entrée/sortie)
      ne sont pas inclus dans le modèle analytique. Ces effets expliquent
      l'écart résiduel entre la cascade iris idéale et le prototype de Chebyshev,
      et motivent une validation par solveur 3D (HFSS/CST) avant fabrication.
    """)
    st.caption("Projet 17 — Filière GSR · Modèles NumPy + interface Streamlit")
