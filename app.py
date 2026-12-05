import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime

# Configuration de la page
st.set_page_config(page_title="Radar Rotations V25", page_icon="⚡", layout="wide")

# Optimisation CSS maximale pour écran GSM
st.markdown("""
    <style>
        header[data-testid="stHeader"] {display: none;}
        .block-container {padding-top: 0.6rem; padding-bottom: 1rem; padding-left: 0.5rem; padding-right: 0.5rem;}
        h1 {font-size: 1.35rem !important; margin-bottom: 0.1rem !important;}
        h3 {font-size: 1.1rem !important; margin-top: 0.7rem !important; margin-bottom: 0.3rem !important;}
        [data-testid="stMetricValue"] {font-size: 1.15rem !important;}
        [data-testid="stMetricLabel"] {font-size: 0.8rem !important;}
    </style>
""", unsafe_allow_html=True)

st.title("⚡ Radar Rotations & Flux (V25)")

# Barre de contrôle GSM
c1, c2, c3 = st.columns([1.1, 1.3, 1.4])
with c1:
    if st.button("🔄 Actualiser", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
with c2:
    mode_gsm = st.toggle("📱 Mode GSM", value=True)
with c3:
    top_flop_only = st.toggle("🎯 Top 5 / Flop 5", value=True)

st.caption(f"MàJ : {datetime.now().strftime('%d/%m %H:%M')} • Force Relative vs Indice • RVOL 20j")

# ==============================================================================
# 0. UTILITAIRE FORMATAGE MONTANT FINANCIER ($ / €)
# ==============================================================================
def formater_flux(montant):
    if montant >= 1_000_000_000:
        return f"{montant / 1_000_000_000:.1f}Md"
    elif montant >= 1_000_000:
        return f"{montant / 1_000_000:.0f}M"
    elif montant >= 1_000:
        return f"{montant / 1_000:.0f}k"
    return f"{montant:.0f}"

# ==============================================================================
# 1. NIVEAU 1 : CLIMAT MARCHÉ & BAROMÈTRE OFFENSE VS DÉFENSE
# ==============================================================================
@st.cache_data(ttl=300)
def analyser_climat_marche():
    tickers = ["SPY", "EXSA.DE", "TLT", "GC=F", "XLY", "XLP", "RSP"]
    data = yf.download(tickers, period="35d", interval="1d", progress=False)
    prix = data["Close"].ffill().dropna(how="all")
    
    def var_pct(t, nb_jours):
        if t not in prix.columns:
            return 0.0
        s = prix[t].dropna()
        if len(s) <= nb_jours:
            return 0.0
        return round(((s.iloc[-1] / s.iloc[-(nb_jours + 1)]) - 1) * 100, 2)

    spy_1j, spy_5j = var_pct("SPY", 1), var_pct("SPY", 5)
    eu_1j, eu_5j = var_pct("EXSA.DE", 1), var_pct("EXSA.DE", 5)
    or_1j, or_5j = var_pct("GC=F", 1), var_pct("GC=F", 5)
    tlt_1j = var_pct("TLT", 1)
    
    # Ratios professionnels : Offense vs Défense (XLY/XLP) & Largeur (RSP/SPY)
    offense_1j = round(var_pct("XLY", 1) - var_pct("XLP", 1), 2)
    offense_5j = round(var_pct("XLY", 5) - var_pct("XLP", 5), 2)
    largeur_5j = round(var_pct("RSP", 5) - spy_5j, 2)
    
    if offense_5j > 0.4 and spy_1j >= -0.3:
        verdict = "🟢 OFFENSIF (Privilégier Tech, Cycliques, Croissance)"
    elif offense_5j < -0.4 or (or_1j > 0.5 and spy_1j < -0.5):
        verdict = "🛡️ DÉFENSIF (Privilégier Santé, Alimentation, Or, Dividendes)"
    else:
        verdict = "🟡 ROTATION SÉLECTIVE (Cibler uniquement les leaders en Force Relative)"
        
    metrics = {
        "spy_1j": spy_1j, "spy_5j": spy_5j,
        "eu_1j": eu_1j, "eu_5j": eu_5j,
        "or_1j": or_1j, "or_5j": or_5j,
        "offense_1j": offense_1j, "offense_5j": offense_5j,
        "largeur_5j": largeur_5j
    }
    return verdict, metrics

# ==============================================================================
# 2. NIVEAU 2 : FORCE RELATIVE (1J / 5J / 20J) & RVOL 20J PAR THÉMATIQUE
# ==============================================================================
@st.cache_data(ttl=300)
def analyser_secteurs_v25(themes_dict, benchmark_ticker, devise, titre_zone, gsm=True, top_flop=True):
    tous_tickers = list(themes_dict.keys()) + [benchmark_ticker]
    data = yf.download(tous_tickers, period="35d", interval="1d", progress=False)
    prix = data["Close"].ffill().dropna(axis=1, how="all")
    vol = data["Volume"].fillna(0)
    
    if benchmark_ticker not in prix.columns:
        return pd.DataFrame(), go.Figure(), []
        
    s_bench = prix[benchmark_ticker].dropna()
    bench_1j = ((s_bench.iloc[-1] / s_bench.iloc[-2]) - 1) * 100
    bench_5j = ((s_bench.iloc[-1] / s_bench.iloc[-6]) - 1) * 100 if len(s_bench) >= 6 else 0
    bench_20j = ((s_bench.iloc[-1] / s_bench.iloc[-21]) - 1) * 100 if len(s_bench) >= 21 else 0
    
    resultats = []
    for t, nom in themes_dict.items():
        if t not in prix.columns:
            continue
        s = prix[t].dropna()
        if len(s) < 21:
            continue
            
        p_1j = ((s.iloc[-1] / s.iloc[-2]) - 1) * 100
        p_5j = ((s.iloc[-1] / s.iloc[-6]) - 1) * 100
        p_20j = ((s.iloc[-1] / s.iloc[-21]) - 1) * 100
        
        # Force Relative = Performance du secteur MOINS performance de l'indice
        fr_1j = round(p_1j - bench_1j, 2)
        fr_5j = round(p_5j - bench_5j, 2)
        fr_20j = round(p_20j - bench_20j, 2)
        
        # Flux financier réel ($) & RVOL sur 20 jours
        if t in vol.columns:
            v_s = vol[t].reindex(s.index).fillna(0)
            flux_serie = s * v_s
            flux_auj = flux_serie.iloc[-1]
            flux_moy_20j = flux_serie.iloc[-21:-1].mean()
            rvol = round(flux_auj / flux_moy_20j, 1) if flux_moy_20j > 0 else 1.0
        else:
            flux_auj, rvol = 0, 1.0
            
        # Diagnostic automatique de rotation
        if fr_1j > 0.2 and fr_5j > 0.3 and p_1j > 0:
            signal = "🟢 Leader"
        elif fr_1j > 0.3 and fr_5j > 0 and fr_20j < 0:
            signal = "⚡ Réveil rapide"
        elif fr_1j > 0.2 and p_1j <= 0:
            signal = "🟠 Résistance"
        elif fr_1j < -0.2 and fr_5j < -0.3:
            signal = "🔴 Fuite"
        else:
            signal = "⚪ Neutre"
            
        flux_texte = f"{formater_flux(flux_auj)}{devise} ({rvol}x)"
        
        resultats.append({
            "Thème": nom,
            "ETF": t,
            "Signal": signal,
            "FR 1j": fr_1j,
            "FR 5j": fr_5j,
            "FR 20j": fr_20j,
            "Prix 1j": round(p_1j, 2),
            "Flux (RVOL)": flux_texte,
            "_rvol": rvol
        })
        
    df = pd.DataFrame(resultats).sort_values(by=["FR 5j", "FR 1j"], ascending=[False, False])
    
    # Top 3 opportunités du moment
    leaders = df[(df["FR 5j"] > 0) & (df["FR 1j"] > 0)].head(3)["Thème"].tolist()
    
    # Filtrage Top 5 / Flop 5 pour lisibilité GSM
    if top_flop and len(df) > 10:
        df_affiche = pd.concat([df.head(5), df.tail(5)]).drop_duplicates()
    else:
        df_affiche = df
        
    df_graph = df_affiche.sort_values(by="FR 5j", ascending=True)
    
    couleurs_5j = [
        "#00e676" if (f5 > 0 and f1 > 0) else ("#ff9100" if f5 > 0 else "#ff1744")
        for f5, f1 in zip(df_graph["FR 5j"], df_graph["FR 1j"])
    ]
    
    etiquettes = [
        f" {f5:+.1f}% (1j:{f1:+.1f}%)" if f5 >= 0 else f"{f5:+.1f}% (1j:{f1:+.1f}%) "
        for f5, f1 in zip(df_graph["FR 5j"], df_graph["FR 1j"])
    ]
    
    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=df_graph["Thème"], x=df_graph["FR 5j"],
        name="Force Rel. 5j (vs Indice)",
        orientation="h", marker_color=couleurs_5j,
        text=etiquettes, textposition="outside", cliponaxis=False
    ))
    fig.add_trace(go.Bar(
        y=df_graph["Thème"], x=df_graph["FR 20j"],
        name="Force Rel. 20j (Tendance)",
        orientation="h", marker_color="#78909c"
    ))
    
    fig.add_vline(x=0, line_color="white", line_width=1.5)
    
    hauteur = max(320, len(df_graph) * (38 if gsm else 46))
    fig.update_layout(
        title=dict(text=f"{titre_zone} — Force Relative vs Indice", font=dict(size=13 if gsm else 16)),
        barmode="group", bargap=0.22, bargroupgap=0.05,
        xaxis_title="⬅️ Moins bien que l'indice | 0% | Bat l'indice ➡️",
        yaxis_title="", height=hauteur, template="plotly_dark",
        font=dict(size=11 if gsm else 13),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0, font=dict(size=10)),
        margin=dict(l=5, r=95 if gsm else 130, t=60, b=25)
    )
    
    if gsm:
        cols = ["Thème", "FR 1j", "FR 5j", "Flux (RVOL)"]
    else:
        cols = ["Thème", "ETF", "Signal", "Prix 1j", "FR 1j", "FR 5j", "FR 20j", "Flux (RVOL)"]
        
    return df_affiche[cols], fig, leaders

# ==============================================================================
# 3. TOP 5 ACTIONS LEADERS (MOMENTUM + RVOL > 1.2x)
# ==============================================================================
@st.cache_data(ttl=300)
def top5_actions_v25():
    univers = {
        "NVDA": ("Nvidia", "Semi US"), "AVGO": ("Broadcom", "Semi US"),
        "PLTR": ("Palantir", "IA/Déf US"), "CRWD": ("CrowdStrike", "Cyber US"),
        "LMT": ("Lockheed", "Défense US"), "RTX": ("RTX Corp", "Défense US"),
        "CCJ": ("Cameco", "Uranium US"), "FCX": ("Freeport", "Cuivre US"),
        "NEM": ("Newmont", "Or US"), "LLY": ("Eli Lilly", "Pharma US"),
        "XOM": ("Exxon", "Pétrole US"), "COIN": ("Coinbase", "Crypto US"),
        "ASML.AS": ("ASML", "Semi EU"), "RHM.DE": ("Rheinmetall", "Défense EU"),
        "HO.PA": ("Thales", "Défense EU"), "SAF.PA": ("Safran", "Défense EU"),
        "MC.PA": ("LVMH", "Luxe EU"), "SAP.DE": ("SAP", "Logiciels EU"),
        "SU.PA": ("Schneider", "Élec EU"), "TTE.PA": ("TotalEnergies", "Énergie EU"),
        "SAN.PA": ("Sanofi", "Santé EU"), "AIR.PA": ("Airbus", "Aéro EU")
    }
    data = yf.download(list(univers.keys()), period="25d", interval="1d", progress=False)
    prix = data["Close"].ffill().dropna(axis=1, how="all")
    vol = data["Volume"].fillna(0)
    
    candidats = []
    for t, (nom, sec) in univers.items():
        if t not in prix.columns:
            continue
        s = prix[t].dropna()
        if len(s) < 21:
            continue
        p_1j = round(((s.iloc[-1] / s.iloc[-2]) - 1) * 100, 2)
        p_5j = round(((s.iloc[-1] / s.iloc[-6]) - 1) * 100, 2)
        
        if t in vol.columns:
            v_s = vol[t].reindex(s.index).fillna(0)
            v_moy = v_s.iloc[-21:-1].mean()
            rvol = round(v_s.iloc[-1] / v_moy, 1) if v_moy > 0 else 1.0
        else:
            rvol = 1.0
            
        if p_1j > 0 and p_5j > 0:
            candidats.append({
                "Action": nom, "Thème": sec,
                "1j": f"+{p_1j}%", "5j": f"+{p_5j}%",
                "RVOL": f"{rvol}x", "_score": p_5j * rvol
            })
    if not candidats:
        return pd.DataFrame(columns=["Action", "Thème", "1j", "5j", "RVOL"])
    return pd.DataFrame(candidats).sort_values(by="_score", ascending=False).head(5).drop(columns=["_score"])

# ==============================================================================
# 4. AFFICHAGE DE L'INTERFACE GSM & PC
# ==============================================================================
with st.spinner("Analyse des forces relatives..."):
    verdict, m = analyser_climat_marche()
    
    thematiques_us = {
        "SMH": "🔌 Semi-cond.", "IGV": "💻 Logiciels", "BOTZ": "🤖 Robotique/IA",
        "CIBR": "🛡️ Cybersécurité", "ITA": "🚀 Défense US", "URA": "☢️ Uranium",
        "ICLN": "☀️ Clean Energy", "OIH": "🛢️ Pétrole Serv.", "GDX": "🪙 Mines d'Or",
        "SIL": "🥈 Mines Argent", "COPX": "🧱 Cuivre", "LIT": "🔋 Lithium",
        "REMX": "🧲 Terres Rares", "MOO": "🌾 Agroalim.", "XBI": "🧬 Biotech",
        "IWM": "🏭 Small Caps", "SCHD": "💰 Dividendes", "IBIT": "₿ Bitcoin"
    }
    
    thematiques_europe = {
        "DFNS.DE": "🚀 Défense EU", "EXV3.DE": "🔌 Tech/Semi EU", "LUXE.PA": "👜 Luxe EU",
        "IQQH.DE": "☀️ Clean EU", "EXV4.DE": "🧬 Santé EU", "EXV5.DE": "🚗 Auto/Élec EU",
        "EXV1.DE": "🏦 Banques EU", "EXH5.DE": "☂️ Assurances EU", "EXH4.DE": "⚙️ Industrie EU",
        "EXV6.DE": "⛏️ Matières 1ères", "EXV7.DE": "🧪 Chimie EU", "EXV8.DE": "🏗️ Construction",
        "EXH1.DE": "🛢️ Pétrole/Gaz EU", "EXH3.DE": "🍷 Alimentation", "EXH9.DE": "⚡ Électricité EU",
        "EXI5.DE": "🏢 Immobilier EU"
    }
    
    df_us, fig_us, leaders_us = analyser_secteurs_v25(thematiques_us, "SPY", "$", "🇺🇸 US vs S&P 500", gsm=mode_gsm, top_flop=top_flop_only)
    df_eu, fig_eu, leaders_eu = analyser_secteurs_v25(thematiques_europe, "EXSA.DE", "€", "🇪🇺 EU vs STOXX 600", gsm=mode_gsm, top_flop=top_flop_only)
    df_top5 = top5_actions_v25()

# Bloc 1 : Diagnostic immédiat (Cartes adaptées GSM)
st.info(f"**{verdict}**")

col_a, col_b, col_c, col_d = st.columns(4)
col_a.metric("🇺🇸 S&P 500", f"{m['spy_1j']:+.2f}%", f"5j: {m['spy_5j']:+.2f}%")
col_b.metric("🇪🇺 STOXX 600", f"{m['eu_1j']:+.2f}%", f"5j: {m['eu_5j']:+.2f}%")
col_c.metric("⚔️ Off/Déf (5j)", f"{m['offense_5j']:+.2f}%", f"1j: {m['offense_1j']:+.2f}%")
col_d.metric("🪙 Or", f"{m['or_1j']:+.2f}%", f"5j: {m['or_5j']:+.2f}%")

# Synthèse textuelle des leaders actuels
if leaders_us or leaders_eu:
    st.success(f"🎯 **Secteurs en tête :** 🇺🇸 {', '.join(leaders_us) if leaders_us else 'Aucun'} | 🇪🇺 {', '.join(leaders_eu) if leaders_eu else 'Aucun'}")

# Bloc 2 : Onglets tactiles
tab_us, tab_eu, tab_actions, tab_guide = st.tabs(["🇺🇸 US", "🇪🇺 Europe", "🏦 Top 5", "ℹ️ Lecture"])
config_plotly = {"staticPlot": mode_gsm, "displayModeBar": not mode_gsm}

with tab_us:
    st.plotly_chart(fig_us, use_container_width=True, config=config_plotly)
    st.dataframe(df_us, use_container_width=True, hide_index=True)

with tab_eu:
    st.plotly_chart(fig_eu, use_container_width=True, config=config_plotly)
    st.dataframe(df_eu, use_container_width=True, hide_index=True)

with tab_actions:
    if not df_top5.empty:
        st.dataframe(df_top5, use_container_width=True, hide_index=True)
    else:
        st.write("Aucune action leader en accélération aujourd'hui.")

with tab_guide:
    st.markdown("""
    * **FR 1j / FR 5j / FR 20j (Force Relative) :** Écart de performance entre le thème et son indice (**S&P 500** ou **STOXX 600**). Un chiffre positif signifie que le secteur bat le marché.
    * **Réveil rapide :** `FR 20j` négatif mais `FR 5j` et `FR 1j` positifs ➔ l'argent revient sur un thème délaissé.
    * **Flux (RVOL) :** Montant réel échangé aujourd'hui (en Millions/Milliards) et multiple par rapport à la moyenne des 20 derniers jours (`1.5x` = +50 % d'activité).
    * **⚔️ Off/Déf :** Compare la consommation cyclique (`XLY`) à la consommation de base (`XLP`). Positif = appétit pour le risque ; Négatif = repli défensif.
    """)
