"""Script de simulation et d'export des résultats — Projet 17.

Exécution :
    py -3 scripts/simuler.py

Produit :
    resultats/*.csv, resultats/synthese_optimale.json  (tableaux numériques)
    figures/*.png                                      (figures scientifiques)

Deux modèles sont calculés :
    1. Circuit équivalent à résonateurs couplés (synthèse de Chebyshev exacte) ;
    2. Cascade physique iris inductifs + cavités TE10 avec pertes du cuivre.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from filtre import (
    CahierDesCharges, CouplagesResonateurs, FiltreIrisCavites,
    GUIDE_WR90, SIGMA_CU, conception_initiale, evaluer_cdc,
    etude_couplages, etude_nombre_cavites, grille_frequences,
    optimiser_cahier_des_charges, optimiser_iris, parametres_inverseurs,
    simuler_couples,
)

RES = ROOT / "resultats"
FIG = ROOT / "figures"
RES.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 200, "font.size": 10,
    "axes.grid": True, "grid.alpha": 0.3, "axes.titlesize": 12,
})

cdc = CahierDesCharges()
f = grille_frequences(cdc, cdc.f0 - 2.4e9, cdc.f0 + 2.4e9, n=1201)


def saving(fig, name: str):
    out = FIG / name
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print("  figure :", out.name)


print("=== 1. Synthèse du circuit équivalent (résonateurs couplés) ===")
opt = optimiser_cahier_des_charges(cdc)
best = opt["meilleur"]
n_opt, rip_opt, q0_opt = int(best["N"]), best["ripple_dB"], best["Q0"]
res_cpl = simuler_couples(cdc, n_opt, rip_opt, q0_opt, f)
cpl = res_cpl["couplages"]
m_cpl = res_cpl["cdc"]
print("  configuration optimale :", {k: (round(v, 4) if isinstance(v, float) else v)
                                     for k, v in best.items()})

pd.DataFrame({
    "f_Hz": f,
    "S11_dB": res_cpl["s11_db"],
    "S21_dB": res_cpl["s21_db"],
}).to_csv(RES / "reponse_equivalents_couples.csv", index=False)
pd.DataFrame(opt["tableau"]).round(5).to_csv(RES / "recherche_config_optimale.csv", index=False)

print("=== 2. Dimensionnement physique (iris inductifs + cavités WR-90, cuivre) ===")
N_PHYS = 5
filtre_init = conception_initiale(N_PHYS, cdc.f0, cdc.bw, cdc, GUIDE_WR90, SIGMA_CU)
filtre_phys, info_opt = optimiser_iris(filtre_init, cdc, iterations=150)
res_phys = filtre_phys.simuler(f)
m_phys = evaluer_cdc(res_phys, cdc)
print("  optimisation iris : coût =", round(info_opt["cout"], 2),
      "itérations =", info_opt["iterations"])
print("  métriques CDC     :", {k: (round(v, 4) if isinstance(v, (float, np.floating)) else v)
                               for k, v in m_phys.items() if k != "rejection_db"})
print("  réjection         :", {f"{k/1e9:.0f} GHz": round(v, 2)
                               for k, v in m_phys["rejection_db"].items()})

df_phys = pd.DataFrame({
    "f_Hz": f,
    "S11_dB": res_phys["s11_db"],
    "S21_dB": res_phys["s21_db"],
})
for j, sj in enumerate(res_phys["s_iris"]):
    df_phys[f"s_iris_{j}"] = sj
df_phys.to_csv(RES / "reponse_physique_iris.csv", index=False)

syn = parametres_inverseurs(N_PHYS, cdc.f0, cdc.bw, cdc.ripple_db)
s_opt = filtre_phys.susceptances(np.array([cdc.f0]))[:, 0]
j_opt = 2.0 / (s_opt + np.sqrt(s_opt**2 + 4.0))
pd.DataFrame({
    "element": [f"iris {j}" for j in range(N_PHYS + 1)],
    "largeur_mm": filtre_phys.largeurs_iris * 1e3,
    "s_f0": s_opt,
    "J_f0": j_opt,
    "J_synthese": syn["j_inv"],
}).to_csv(RES / "dimensions_iris.csv", index=False)
pd.DataFrame({
    "cavite": [f"TE101_{i+1}" for i in range(N_PHYS)],
    "longueur_mm": filtre_phys.longueurs_cavites * 1e3,
    "theta_deg": np.degrees(res_phys["beta"][np.argmin(abs(f - cdc.f0))]
                            * filtre_phys.longueurs_cavites),
}).to_csv(RES / "dimensions_cavites.csv", index=False)

print("=== 3. Études paramétriques ===")
tab_n = etude_nombre_cavites(cdc, ns=(2, 3, 4, 5, 6, 7), ripple_db=0.10, q0=2000.0)
df_n = pd.DataFrame(tab_n)
df_n.to_csv(RES / "etude_nombre_cavites.csv", index=False)

tab_k = etude_couplages(cdc, n=5, ripple_db=0.10, q0=2000.0)
df_k = pd.DataFrame(tab_k)
df_k.to_csv(RES / "etude_couplages.csv", index=False)

# Influence des pertes sur le dimensionnement physique retenu
rows_loss = []
for nom, sig, td in [("Parois parfaites (PEC)", None, 0.0),
                     ("Cuivre σ = 5.8e7 S/m", SIGMA_CU, 0.0),
                     ("Cuivre + tan δ = 0.001", SIGMA_CU, 0.001),
                     ("Cuivre + tan δ = 0.005", SIGMA_CU, 0.005)]:
    ft = FiltreIrisCavites(filtre_phys.largeurs_iris, filtre_phys.longueurs_cavites,
                           GUIDE_WR90, sig, 1.0, td)
    mm = evaluer_cdc(ft.simuler(f), cdc)
    rows_loss.append({
        "hypothese": nom, "f_3db_GHz": mm["f_3db"] / 1e9,
        "BW_MHz": mm["bw_3db"] / 1e6, "IL_max_dB": mm["il_max_db"],
        "rej_9GHz_dB": mm["rejection_db"][9e9],
        "rej_11GHz_dB": mm["rejection_db"][11e9], "conforme": mm["conforme"],
    })
df_loss = pd.DataFrame(rows_loss)
df_loss.to_csv(RES / "etude_pertes.csv", index=False)

# Tableau comparatif final au cahier des charges
tab_cdc = pd.DataFrame([
    {"Critère": "Fréquence centrale f₀", "Objectif": "10 GHz",
     "Circuit équivalent": f"{m_cpl['f_3db']/1e9:.3f} GHz",
     "Iris + cavités (cuivre)": f"{m_phys['f_3db']/1e9:.3f} GHz",
     "Statut": "✅" if abs(m_phys["f_3db"] - cdc.f0) <= 0.05 * cdc.bw else "❌"},
    {"Critère": "Bande passante à −3 dB", "Objectif": "500 MHz",
     "Circuit équivalent": f"{m_cpl['bw_3db']/1e6:.0f} MHz",
     "Iris + cavités (cuivre)": f"{m_phys['bw_3db']/1e6:.0f} MHz",
     "Statut": "✅" if abs(m_phys["bw_3db"] - cdc.bw) <= 0.10 * cdc.bw else "❌"},
    {"Critère": "Pertes d'insertion (bande utile)", "Objectif": "< 1 dB",
     "Circuit équivalent": f"{m_cpl['il_max_db']:.3f} dB",
     "Iris + cavités (cuivre)": f"{m_phys['il_max_db']:.3f} dB",
     "Statut": "✅" if m_phys["il_max_db"] < 1.0 else "❌"},
    {"Critère": "Réjection à 9 GHz", "Objectif": "> 30 dB",
     "Circuit équivalent": f"{-m_cpl['rejection_db'][9e9]:.1f} dB",
     "Iris + cavités (cuivre)": f"{-m_phys['rejection_db'][9e9]:.1f} dB",
     "Statut": "✅" if m_phys["rejection_db"][9e9] <= -30 else "❌"},
    {"Critère": "Réjection à 11 GHz", "Objectif": "> 30 dB",
     "Circuit équivalent": f"{-m_cpl['rejection_db'][11e9]:.1f} dB",
     "Iris + cavités (cuivre)": f"{-m_phys['rejection_db'][11e9]:.1f} dB",
     "Statut": "✅" if m_phys["rejection_db"][11e9] <= -30 else "❌"},
])
tab_cdc.to_csv(RES / "comparaison_cdc.csv", index=False)
print(tab_cdc.to_string(index=False))

fg = f / 1e9

print("=== 4. Figures ===")
# 4.1 Réponse complète des deux modèles
fig, ax = plt.subplots(figsize=(10, 5))
ax.plot(fg, res_cpl["s21_db"], lw=2.0, label=f"Résonateurs couplés (N={n_opt})")
ax.plot(fg, res_phys["s21_db"], lw=2.0, label="Iris + cavités WR-90 (cuivre, N=5)")
ax.plot(fg, res_phys["s11_db"], lw=1.2, ls="--", color="#d62728", alpha=0.8,
        label="S₁₁ (modèle physique)")
ax.axvspan(9.75, 10.25, color="#2ca02c", alpha=0.10, label="Bande cible 500 MHz")
for x in (9.0, 11.0):
    ax.axvline(x, color="grey", ls=":", lw=1)
ax.axhline(-3, color="black", ls=":", lw=1)
ax.axhline(-30, color="purple", ls=":", lw=1)
ax.set(xlim=(fg.min(), fg.max()), ylim=(-100, 5), xlabel="Fréquence (GHz)",
       ylabel="Paramètres S (dB)", title="Projet 17 — Réponse fréquentielle du filtre passe-bande")
ax.legend(loc="lower right", fontsize=9)
saving(fig, "reponse_filtre_optimal.png")

# 4.2 Zoom bande passante
fig, ax = plt.subplots(figsize=(10, 4.2))
ax.plot(fg, res_cpl["s21_db"], lw=2.0, label="Circuit équivalent")
ax.plot(fg, res_phys["s21_db"], lw=2.0, label="Iris + cavités (cuivre)")
ax.axhline(-3, color="black", ls=":", lw=1)
ax.axvspan(cdc.bornes_utile[0] / 1e9, cdc.bornes_utile[1] / 1e9,
           color="#2ca02c", alpha=0.10, label="Bande utile (±45 % BW)")
ax.set(xlim=(9.6, 10.4), ylim=(-6, 1.5), xlabel="Fréquence (GHz)",
       ylabel="S₂₁ (dB)", title="Zoom sur la bande passante (−3 dB / pertes d'insertion)")
ax.legend(fontsize=9)
saving(fig, "zoom_bande_passante.png")

# 4.3 Influence de N
fig, ax1 = plt.subplots(figsize=(9, 4))
ax1.plot(df_n["N"], -df_n["rej_11GHz_dB"], "o-", color="#1f77b4",
         label="Réjection à 11 GHz")
ax1.axhline(30, color="#1f77b4", ls=":", lw=1)
ax1.set(xlabel="Nombre de cavités N", ylabel="Réjection à 11 GHz (dB)",
       title="Influence du nombre de cavités")
ax2 = ax1.twinx()
ax2.plot(df_n["N"], df_n["IL_max_dB"], "s-", color="#d62728",
         label="Pertes d'insertion max")
ax2.axhline(1.0, color="#d62728", ls=":", lw=1)
ax2.set_ylabel("Pertes d'insertion max (dB)", color="#d62728")
ax1.grid(True, alpha=0.3)
saving(fig, "influence_N.png")

# 4.4 Influence des couplages
fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(df_k["facteur_k"], df_k["BW_MHz"], "o-", color="#1f77b4", label="BW −3 dB")
ax.axhline(500, color="#1f77b4", ls=":", lw=1)
ax2 = ax.twinx()
ax2.plot(df_k["facteur_k"], df_k["IL_max_dB"], "s-", color="#d62728",
         label="IL max")
ax2.set_ylabel("IL max (dB)", color="#d62728")
ax.set(xlabel="Mise à l'échelle des couplages kᵢ,ᵢ₊₁",
       ylabel="Bande passante (MHz)", title="Sensibilité aux coefficients de couplage")
ax.grid(True, alpha=0.3)
saving(fig, "influence_couplages.png")

# 4.5 Influence des pertes
fig, ax = plt.subplots(figsize=(9, 3.8))
ax.bar(df_loss["hypothese"], df_loss["IL_max_dB"], color="#ff7f0e", width=0.55)
ax.axhline(1.0, color="red", ls="--", label="Limite cahier des charges (1 dB)")
ax.set(ylabel="Pertes d'insertion max (dB)", title="Influence des pertes conductrices et diélectriques")
ax.tick_params(axis="x", labelsize=8)
ax.legend()
saving(fig, "influence_pertes.png")

# 4.6 Champs TE101 dans une cavité
L_moy = float(np.mean(filtre_phys.longueurs_cavites))
x = np.linspace(0, GUIDE_WR90.a, 120)
z = np.linspace(0, L_moy, 140)
xx, zz = np.meshgrid(x, z)
ch = GUIDE_WR90.champs_te101(xx, zz, L_moy, phase=np.pi / 4)
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 3.4))
im = ax1.pcolormesh(xx * 1e3, zz * 1e3, ch["Ey"].real, cmap="RdBu_r", shading="auto")
fig.colorbar(im, ax=ax1, label="Re(Eᵧ) normalisé")
ax1.set(xlabel="x (mm)", ylabel="z (mm)", title=f"Champ Eᵧ — cavité TE₁₀₁ (L = {L_moy*1e3:.2f} mm)")
mag = np.hypot(np.abs(ch["Hx"]), np.abs(ch["Hz"]))
im2 = ax2.pcolormesh(xx * 1e3, zz * 1e3, mag / mag.max(), cmap="viridis", shading="auto")
fig.colorbar(im2, ax=ax2, label="|H| / |H|max")
ax2.set(xlabel="x (mm)", ylabel="z (mm)", title="Module du champ magnétique H")
saving(fig, "champs_te101.png")

# 4.7 Topologie et prototype
fig, ax = plt.subplots(figsize=(10, 2.4))
for i in range(N_PHYS):
    x0 = i * 1.6 + 0.25
    ax.add_patch(plt.Rectangle((x0, 0.15), 1.1, 0.55, facecolor="#dbeafe",
                               edgecolor="#1f77b4", lw=1.5))
    ax.text(x0 + 0.55, 0.425, f"Cav. {i+1}\n{filtre_phys.longueurs_cavites[i]*1e3:.2f} mm",
            ha="center", va="center", fontsize=8)
    xi = x0 + 1.225
    ax.plot([xi, xi], [0.0, 0.70], color="#d62728", lw=3)
    ax.text(xi, 0.78, f"d{filtre_phys.largeurs_iris[i]*1e3:.1f}",
            ha="center", fontsize=7, color="#d62728")
xi = (N_PHYS - 1) * 1.6 + 1.475
ax.plot([xi, xi], [0.0, 0.70], color="#d62728", lw=3)
ax.text(xi, 0.78, f"d{N_PHYS}={filtre_phys.largeurs_iris[-1]*1e3:.1f}",
        ha="center", fontsize=7, color="#d62728")
ax.set_xlim(-0.15, (N_PHYS - 1) * 1.6 + 1.75)
ax.set_ylim(-0.05, 1.05)
ax.axis("off")
ax.set_title("Topologie du filtre physique WR-90 (dimensions en mm)")
saving(fig, "topologie_iris.png")

proto = cpl.prototype
om = np.linspace(0, 1.6, 400)
fig, ax = plt.subplots(figsize=(7, 3))
ax.plot(om, 20 * np.log10(np.maximum(proto.reponse_passe_bas(om), 1e-6)),
        label="Circuit prototype", lw=2)
ax.plot(om, 20 * np.log10(np.maximum(proto.reponse_chebyshev_analytique(om), 1e-6)),
        "--", label="Chebyshev exact", lw=1.5)
ax.set(xlabel=r"$\Omega$ (fréquence normalisée)", ylabel=r"$|S_{21}|$ (dB)",
       ylim=(-60, 2), title="Réponse du prototype passe-bas de Chebyshev")
ax.legend(fontsize=9)
saving(fig, "response_prototype.png")

# Synthèse JSON
synthese = {
    "cahier_des_charges": {
        "f0_GHz": cdc.f0 / 1e9, "bw_3dB_MHz": cdc.bw / 1e6,
        "il_max_dB": cdc.il_max_db, "rej_min_dB": cdc.rej_min_db,
        "f_rej_GHz": [v / 1e9 for v in cdc.f_rej],
    },
    "circuit_equivalent_optimal": {k: (float(v) if isinstance(v, (float, np.floating))
                                       else v) for k, v in best.items()},
    "guide": {"nom": GUIDE_WR90.nom, "a_mm": GUIDE_WR90.a * 1e3,
              "b_mm": GUIDE_WR90.b * 1e3,
              "fc10_GHz": GUIDE_WR90.fc_te(1, 0) / 1e9,
              "lambda_g_f0_mm": float(GUIDE_WR90.parametres(cdc.f0)["lambda_g"]) * 1e3,
              "z_te_f0_ohm": float(np.abs(GUIDE_WR90.parametres(cdc.f0)["z_te"])),
              "beta_f0_rad_m": float(GUIDE_WR90.parametres(cdc.f0)["beta"]),
              "alpha_cu_f0_dB_m": float(GUIDE_WR90.alpha_conducteur(cdc.f0)) * 8.686},
    "modele_physique": {
        "N": N_PHYS,
        "largeurs_iris_mm": (filtre_phys.largeurs_iris * 1e3).tolist(),
        "longueurs_cavites_mm": (filtre_phys.longueurs_cavites * 1e3).tolist(),
        "s_iris_f0": s_opt.tolist(),
        "cout_optimisation": info_opt["cout"],
        "f_3db_GHz": m_phys["f_3db"] / 1e9,
        "bw_3db_MHz": m_phys["bw_3db"] / 1e6,
        "il_max_dB": m_phys["il_max_db"],
        "rl_min_dB": m_phys["rl_min_db"],
        "rej_9GHz_dB": m_phys["rejection_db"][9e9],
        "rej_11GHz_dB": m_phys["rejection_db"][11e9],
        "conforme": m_phys["conforme"],
    },
    "circuit_equivalent_metrics": {
        "f_3db_GHz": m_cpl["f_3db"] / 1e9, "bw_3db_MHz": m_cpl["bw_3db"] / 1e6,
        "il_max_dB": m_cpl["il_max_db"], "rej_9GHz_dB": m_cpl["rejection_db"][9e9],
        "rej_11GHz_dB": m_cpl["rejection_db"][11e9], "conforme": m_cpl["conforme"],
    },
    "couplages": {"k": cpl.k.tolist(), "qe1": cpl.qe1, "qen": cpl.qen,
                  "b_slope": cpl.b_slope.tolist(), "g": proto.g.tolist(),
                  "gl": proto.gl, "epsilon": proto.epsilon, "delta_r": cpl.delta},
}
(RES / "synthese_optimale.json").write_text(
    json.dumps(synthese, indent=2, ensure_ascii=False), encoding="utf-8")
print("\nTerminé :", len(list(RES.glob("*.csv"))), "CSV,",
      len(list(FIG.glob("*.png"))), "figures, 1 JSON.")
