import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime

# Configuration de la page Web (plein écran & compatible mobile)
st.set_page_config(page_title="Radar Thématiques & Flux V23", page_icon="⚡", layout="wide")
st.title("⚡ Radar des Rotations Thématiques & Prix Réels (US & Europe)")

# Bouton d'actualisation en haut de la page
col_btn, col_info = st.columns([1, 3])
with col_btn:
    if st.button("🔄 Actualiser les données", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
with col_info:
    st.caption(f"Dernière mise à jour : {datetime.now().strftime('%d/%m/%Y à %H:%M:%S')} (Calcul Clôture-à-Clôture • Médiane pure)")

# ==============================================================================
# 0. NIVEAU 0 : BANDEAU D'ALERTE ACTUALITÉS FINANCIÈRES À FORT IMPACT
# ==============================================================================
@st.cache_data(ttl=300)
def recuperer_alertes_marche():
    barometres = ["SPY", "QQQ", "SMH", "GC=F"]
    mots_cles_critiques = [
        "fed", "rate", "inflation", "cpi", "jobs", "payroll", "recession", "ecb", "bce",
        "ai", "nvidia", "openai", "chip", "semiconductor", "tariff", "war", "oil", "crash",
        "surge", "plunge", "sell-off", "rally", "yield", "treasury", "shutdown", "crisis", "defense"
    ]
    alertes = []
    titres_vus = set()
    for ticker in barometres:
        try:
            news_list = yf.Ticker(ticker).news
            for item in news_list:
                contenu = item.get("content", item)
                titre = contenu.get("title", "")
                if not titre or titre in titres_vus:
                    continue
                titre_lower = titre.lower()
                score = sum(1 for mot in mots_cles_critiques if mot in titre_lower)
                if score >= 1:
                    titres_vus.add(titre)
                    source = contenu.get("provider", {}).get("displayName", "Marchés") if isinstance(contenu.get("provider"), dict) else contenu.get("publisher", "Marchés")
                    niveau = "🔴 ALERTE MAJEURE" if score >= 2 else "🟠 INFO CLÉ"
                    alertes.append({"Priorité": niveau, "Source": source, "Titre (Impact Marchés)": titre, "_score": score})
        except Exception:
            continue
    if not alertes:
        return pd.DataFrame(columns=["Priorité", "Source", "Titre (Impact Marchés)"])
    return pd.DataFrame(alertes).sort_values(by="_score", ascending=False).head(5).drop(columns=["_score"])

# ==============================================================================
# 1. NIVEAU 1 : FLUX GLOBAUX (CLÔTURE À CLÔTURE)
# ==============================================================================
@st.cache_data(ttl=300)
def analyser_flux_globaux():
    actifs_globaux = {
        "SPY": "🇺🇸 Actions US (S&P 500)",
        "EXSA.DE": "🇪🇺 Actions Europe (STOXX 600)",
        "TLT": "🏛️ Obligations Long Terme (20 ans)",
        "IEF": "🏛️ Obligations Moyen Terme (7-10 ans)",
        "GC=F": "🪙 Or Physique (Refuge Ultime)"
    }
    data = yf.download(list(actifs_globaux.keys()), period="7d", interval="1h", progress=False)
    prix = data["Close"].ffill().dropna(axis=1, how="all")
    vol = data["Volume"].fillna(0)
    
    bilan = []
    for ticker, nom in actifs_globaux.items():
        if ticker not in prix.columns:
            continue
        serie_p = prix[ticker].dropna()
        jours = sorted(list(set(serie_p.index.date)))
        if len(jours) < 2:
            continue
            
        dernier_jour = jours[-1]
        avant_dernier = jours[-2]
        if len(serie_p[serie_p.index.date == dernier_jour]) < 2 and len(jours) >= 3:
            dernier_jour = jours[-2]
            avant_dernier = jours[-3]
            
        cloture_j = serie_p[serie_p.index.date == dernier_jour].iloc[-1]
        cloture_veille = serie_p[serie_p.index.date == avant_dernier].iloc[-1]
        
        p_jour = round(((cloture_j / cloture_veille) - 1) * 100, 2)
        p_5j = round(((cloture_j / serie_p.iloc[0]) - 1) * 100, 2)
        
        if ticker in vol.columns:
            v_serie = vol[ticker]
            vol_auj = v_serie[v_serie.index.date == dernier_jour].sum()
            vol_prec = v_serie[v_serie.index.date < dernier_jour]
            nb_jours_prec = max(1, len(np.unique(vol_prec.index.date)))
            vol_moy = vol_prec.sum() / nb_jours_prec
            var_vol = round(((vol_auj - vol_moy) / vol_moy) * 100, 0) if vol_moy > 0 else 0
        else:
            var_vol = 0
            
        bilan.append({
            "Classe d'Actifs": nom,
            "Code": ticker,
            "Variation Jour (%)": p_jour,
            "Sur 5 Jours (%)": p_5j,
            "Volume Jour J": f"{'+' if var_vol >= 0 else ''}{int(var_vol)}%"
        })
        
    df_global = pd.DataFrame(bilan)
    perf_actions = df_global[df_global["Code"].isin(["SPY", "EXSA.DE"])]["Variation Jour (%)"].mean()
    perf_refuges = df_global[df_global["Code"].isin(["TLT", "IEF", "GC=F"])]["Variation Jour (%)"].mean()
    
    if perf_actions > 0.25 and perf_actions > perf_refuges:
        regime = "🟢 ENTRÉE DE CAPITAUX VERS LES ACTIONS (Appétit pour le risque)"
        explication = "Les investisseurs achètent les marchés actions et délaissent les valeurs refuges."
    elif perf_refuges > 0.25 and perf_actions < -0.25:
        regime = "🚨 FUITE DES CAPITAUX HORS DES ACTIONS (Mode Refuge / Risk-Off)"
        explication = "L'argent quitte la bourse pour se réfugier dans les obligations d'État et/ou l'Or."
    elif perf_actions < -0.3 and perf_refuges < -0.3:
        regime = "⚠️ FUITE GÉNÉRALE VERS LE CASH (Liquidités)"
        explication = "Actions et obligations baissent ensemble : les gros acteurs conservent du cash."
    else:
        regime = "🟡 ÉQUILIBRE INTER-MARCHÉS (Rotation interne uniquement)"
        explication = "Pas de fuite massive hors de la bourse ; les capitaux tournent simplement d'une thématique à l'autre."
        
    return df_global, regime, explication

# ==============================================================================
# 2. NIVEAU 2 : VRAIE VARIATION CLÔTURE-À-CLÔTURE + MÉDIANE + 3 COULEURS
# ==============================================================================
@st.cache_data(ttl=300)
def detecter_rotation_et_prix_v23(themes_dict, titre_zone, tickers_exclus_ref=None):
    if tickers_exclus_ref is None:
        tickers_exclus_ref = []
        
    tickers = list(themes_dict.keys())
    data = yf.download(tickers, period="10d", interval="1h", progress=False)
    prix = data["Close"].ffill().dropna(axis=1, how="all")
    vol = data["Volume"].fillna(0)
    
    jours_dispos = sorted(list(set(prix.dropna(how="all").index.date)))
    if len(prix[prix.index.date == jours_dispos[-1]]) < 2:
        jours_dispos = jours_dispos[:-1]
        
    jour_j = jours_dispos[-1]
    jour_m1 = jours_dispos[-2]
    jour_m2 = jours_dispos[-3]
    jour_m3 = jours_dispos[-4]
    jour_m4 = jours_dispos[-5]
    
    def perf_cloture_a_cloture(date_cible, date_veille):
        brutes = {}
        for t in tickers:
            if t not in prix.columns:
                continue
            s = prix[t].dropna()
            s_cible = s[s.index.date == date_cible]
            s_veille = s[s.index.date == date_veille]
            if len(s_cible) >= 1 and len(s_veille) >= 1:
                brutes[t] = ((s_cible.iloc[-1] / s_veille.iloc[-1]) - 1) * 100
                
        valeurs_ref = [val for t, val in brutes.items() if t not in tickers_exclus_ref]
        ref_mediane = np.median(valeurs_ref) if valeurs_ref else 0
        
        ecarts = {t: round(val - ref_mediane, 2) for t, val in brutes.items()}
        brutes_arrondies = {t: round(val, 2) for t, val in brutes.items()}
        return ecarts, brutes_arrondies
        
    ecarts_j, brutes_j = perf_cloture_a_cloture(jour_j, jour_m1)
    ecarts_m1, brutes_m1 = perf_cloture_a_cloture(jour_m1, jour_m2)
    ecarts_m2, brutes_m2 = perf_cloture_a_cloture(jour_m2, jour_m3)
    ecarts_m3, brutes_m3 = perf_cloture_a_cloture(jour_m3, jour_m4)
    
    pics_volume = {}
    for t in tickers:
        if t in vol.columns:
            v_s = vol[t]
            v_auj = v_s[v_s.index.date == jour_j].sum()
            masque_prec = np.isin(v_s.index.date, [jour_m1, jour_m2, jour_m3])
            v_prec = v_s[masque_prec].sum() / 3.0
            pics_volume[t] = round(((v_auj - v_prec) / v_prec) * 100, 0) if v_prec > 0 else 0
        else:
            pics_volume[t] = 0
            
    resultats = []
    for t, e_j in ecarts_j.items():
        if t not in ecarts_m1 or t not in ecarts_m2 or t not in ecarts_m3:
            continue
        nom = themes_dict[t]
        prix_reel_j = brutes_j[t]
        prix_cumul_3j = round(brutes_m3[t] + brutes_m2[t] + brutes_m1[t], 2)
        
        cumul_1j_m3 = round(ecarts_m3[t], 2)
        cumul_2j_m2 = round(cumul_1j_m3 + ecarts_m2[t], 2)
        cumul_3j_hier = round(cumul_2j_m2 + ecarts_m1[t], 2)
        
        if e_j > 0.15 and prix_reel_j > 0:
            statut = "🟢 VRAIE HAUSSE + FLUX ENTRANT"
            priorite = 1
        elif e_j > 0.15 and prix_reel_j <= 0:
            statut = "🟠 RÉSISTANCE RELATIVE (Prix en baisse)"
            priorite = 2
        elif e_j < -0.15 and prix_reel_j > 0:
            statut = "🟡 HAUSSE MOLLE (Sous-performe)"
            priorite = 3
        elif e_j < -0.15 and prix_reel_j <= 0:
            statut = "🔴 CHUTE RÉELLE + FUITE"
            priorite = 5
        else:
            statut = "⚪ NEUTRE"
            priorite = 4
            
        resultats.append({
            "Thématique": nom,
            "ETF": t,
            "Corrélation Flux / Prix": statut,
            "Rotation Jour (%)": e_j,
            "Prix Réel Jour (%)": prix_reel_j,
            "Prix Réel 3j (%)": prix_cumul_3j,
            "Cumul Rot. 3j (%)": cumul_3j_hier,
            "Volume": f"{'+' if pics_volume[t] >= 0 else ''}{int(pics_volume[t])}%",
            "_j3": cumul_1j_m3,
            "_j2": cumul_2j_m2,
            "_hier": cumul_3j_hier,
            "_priorite": priorite
        })
        
    df = pd.DataFrame(resultats).sort_values(by=["_priorite", "Rotation Jour (%)"], ascending=[True, False])
    df_graph = df.sort_values(by="Rotation Jour (%)", ascending=True)
    
    # 3 couleurs : Vert (Vraie hausse), Orange (Résistance relative), Rouge (Sous-performance)
    couleurs_jour = [
        "#00e676" if (rot >= 0 and pr > 0) else ("#ff9100" if rot >= 0 else "#ff1744")
        for rot, pr in zip(df_graph["Rotation Jour (%)"], df_graph["Prix Réel Jour (%)"])
    ]
    
    etiquettes_jour = [
        f" {rot:+.2f}% (Prix: {pr:+.2f}%)" if rot >= 0 else f"{rot:+.2f}% (Prix: {pr:+.2f}%) "
        for rot, pr in zip(df_graph["Rotation Jour (%)"], df_graph["Prix Réel Jour (%)"])
    ]
    
    etiquettes_hier = [
        f" {rot3:+.2f}% (3j: {pr3:+.2f}%)" if rot3 >= 0 else f"{rot3:+.2f}% (3j: {pr3:+.2f}%) "
        for rot3, pr3 in zip(df_graph["_hier"], df_graph["Prix Réel 3j (%)"])
    ]
    
    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=df_graph["Thématique"], x=df_graph["Rotation Jour (%)"],
        name=f"4. Aujourd'hui ({jour_j.strftime('%d/%m')}) : Vert=Hausse | Orange=Résistance | Rouge=Baisse",
        orientation="h", marker_color=couleurs_jour,
        text=etiquettes_jour, textposition="outside", cliponaxis=False
    ))
    fig.add_trace(go.Bar(
        y=df_graph["Thématique"], x=df_graph["_hier"],
        name=f"3. Cumul 3j jusqu'à Hier ({jour_m1.strftime('%d/%m')}) : Rot (Prix 3j)",
        orientation="h", marker_color="#b0bec5",
        text=etiquettes_hier, textposition="outside", cliponaxis=False
    ))
    fig.add_trace(go.Bar(
        y=df_graph["Thématique"], x=df_graph["_j2"],
        name=f"2. Cumul jusqu'à J-2 ({jour_m2.strftime('%d/%m')})",
        orientation="h", marker_color="#78909c"
    ))
    fig.add_trace(go.Bar(
        y=df_graph["Thématique"], x=df_graph["_j3"],
        name=f"1. Rotation J-3 ({jour_m3.strftime('%d/%m')})",
        orientation="h", marker_color="#455a64"
    ))
    
    fig.add_vline(x=0, line_color="white", line_width=2)
    hauteur_dynamique = max(850, len(df_graph) * 58)
    fig.update_layout(
        title=f"{titre_zone} — Clôture-à-Clôture & Médiane Pure ({jour_j.strftime('%d/%m')})",
        barmode="group", bargap=0.25, bargroupgap=0.05,
        xaxis_title="⬅️ Sous la médiane   |   0% (Médiane Actions)   |   Au-dessus de la médiane ➡️",
        yaxis_title="", height=hauteur_dynamique, template="plotly_dark",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, traceorder="reversed"),
        margin=dict(l=10, r=155, t=80, b=30)
    )
    colonnes_finales = ["Thématique", "ETF", "Corrélation Flux / Prix", "Rotation Jour (%)", "Prix Réel Jour (%)", "Prix Réel 3j (%)", "Cumul Rot. 3j (%)", "Volume"]
    return df[colonnes_finales], fig

# ==============================================================================
# 3. NIVEAU 3 : TOP 5 ACTIONS LEADERS THÉMATIQUES (CLÔTURE À CLÔTURE)
# ==============================================================================
@st.cache_data(ttl=300)
def top5_actions_rapide():
    univers = {
        "NVDA": ("Nvidia", "Semi-conducteurs (US)"), "AVGO": ("Broadcom", "Semi-conducteurs (US)"),
        "PLTR": ("Palantir", "IA & Défense (US)"), "CRWD": ("CrowdStrike", "Cybersécurité (US)"),
        "LMT": ("Lockheed Martin", "Défense (US)"), "RTX": ("RTX Corp", "Défense (US)"),
        "CCJ": ("Cameco", "Uranium (US)"), "FCX": ("Freeport-McMoRan", "Cuivre (US)"),
        "NEM": ("Newmont", "Mines d'Or (US)"), "ALB": ("Albemarle", "Lithium (US)"),
        "LLY": ("Eli Lilly", "Biotech/Pharma (US)"), "XOM": ("Exxon Mobil", "Pétrole & Gaz (US)"),
        "SLB": ("SLB", "Services Pétroliers (US)"), "COIN": ("Coinbase", "Crypto (US)"),
        "ASML.AS": ("ASML", "Semi-conducteurs (EU)"), "RHM.DE": ("Rheinmetall", "Défense (EU)"),
        "HO.PA": ("Thales", "Défense (EU)"), "SAF.PA": ("Safran", "Aéro/Défense (EU)"),
        "MC.PA": ("LVMH", "Luxe (EU)"), "RMS.PA": ("Hermès", "Luxe (EU)"),
        "SAP.DE": ("SAP", "Logiciels (EU)"), "SU.PA": ("Schneider", "Électrification (EU)"),
        "TTE.PA": ("TotalEnergies", "Énergie (EU)"), "SAN.PA": ("Sanofi", "Santé (EU)"),
        "AIR.PA": ("Airbus", "Aéronautique (EU)"), "AI.PA": ("Air Liquide", "Chimie/Hydrogène (EU)")
    }
    data = yf.download(list(univers.keys()), period="7d", interval="1h", progress=False)
    prix = data["Close"].ffill().dropna(axis=1, how="all")
    vol = data["Volume"].fillna(0)
    
    candidats = []
    for ticker, (nom, sec) in univers.items():
        if ticker not in prix.columns:
            continue
        p = prix[ticker].dropna()
        jours = sorted(list(set(p.index.date)))
        if len(jours) < 2:
            continue
        dernier_jour = jours[-1]
        avant_dernier = jours[-2]
        if len(p[p.index.date == dernier_jour]) < 2 and len(jours) >= 3:
            dernier_jour = jours[-2]
            avant_dernier = jours[-3]
            
        cloture_j = p[p.index.date == dernier_jour].iloc[-1]
        cloture_veille = p[p.index.date == avant_dernier].iloc[-1]
        perf_jour = round(((cloture_j / cloture_veille) - 1) * 100, 2)
        
        if ticker in vol.columns:
            v_serie = vol[ticker]
            vol_jour = v_serie[v_serie.index.date == dernier_jour].sum()
            vol_hist = v_serie[v_serie.index.date < dernier_jour]
            nb_jours = max(1, len(np.unique(vol_hist.index.date)))
            vol_moy = vol_hist.sum() / nb_jours
            afflux_vol = round(((vol_jour - vol_moy) / vol_moy) * 100, 0) if vol_moy > 0 else 0
        else:
            afflux_vol = 0
            
        if perf_jour > 0 and afflux_vol > 5:
            candidats.append({
                "Action": nom, "Code": ticker, "Thématique": sec,
                "Hausse Jour J": f"+{perf_jour}%",
                "Afflux Volume": f"+{int(afflux_vol)}%",
                "_score": afflux_vol
            })
    if not candidats:
        return pd.DataFrame(columns=["Action", "Code", "Thématique", "Hausse Jour J", "Afflux Volume"])
    return pd.DataFrame(candidats).sort_values(by="_score", ascending=False).head(5).drop(columns=["_score"])

# ==============================================================================
# 4. AFFICHAGE DANS L'APPLICATION WEB STREAMLIT CLOUD
# ==============================================================================
with st.spinner("Chargement des 34 thématiques US & Europe et calcul Clôture-à-Clôture..."):
    df_alertes = recuperer_alertes_marche()
    df_global, regime_global, explication_global = analyser_flux_globaux()
    
    # 18 ETF Thématiques complets — États-Unis
    thematiques_us = {
        "SMH": "🔌 Semi-conducteurs", "IGV": "💻 Logiciels & Cloud", "BOTZ": "🤖 Robotique & IA",
        "CIBR": "🛡️ Cybersécurité", "ITA": "🚀 Défense & Aéro", "URA": "☢️ Uranium & Nucléaire",
        "ICLN": "☀️ Énergies Propres", "OIH": "🛢️ Services Pétroliers", "GDX": "🪙 Mines d'Or",
        "SIL": "🥈 Mines d'Argent", "COPX": "🧱 Cuivre & Mineurs", "LIT": "🔋 Lithium & Batteries",
        "REMX": "🧲 Terres Rares", "MOO": "🌾 Agroalimentaire", "XBI": "🧬 Biotechnologies",
        "IWM": "🏭 Small Caps (Russell)", "SCHD": "💰 Dividendes (Défensif)", "IBIT": "₿ Bitcoin Spot"
    }
    
    # 16 ETF Thématiques & Niches complets — Europe (Xetra / Euronext)
    thematiques_europe = {
        "DFNS.DE": "🚀 Défense Européenne", "EXV3.DE": "🔌 Tech & Semi-conducteurs", "LUXE.PA": "👜 Luxe Européen",
        "IQQH.DE": "☀️ Transition & Clean Energy", "EXV4.DE": "🧬 Santé & Pharma", "EXV5.DE": "🚗 Auto & Électrique",
        "EXV1.DE": "🏦 Banques Européennes", "EXH5.DE": "☂️ Assurances Européennes", "EXH4.DE": "⚙️ Industrie & Aéro",
        "EXV6.DE": "⛏️ Matières Premières", "EXV7.DE": "🧪 Chimie & Gaz Industriels", "EXV8.DE": "🏗️ Construction & Infras",
        "EXH1.DE": "🛢️ Pétrole & Gaz", "EXH3.DE": "🍷 Alimentation & Boissons", "EXH9.DE": "⚡ Électricité & Réseaux",
        "EXI5.DE": "🏢 Immobilier Européen"
    }
    
    df_us, fig_us = detecter_rotation_et_prix_v23(thematiques_us, "🇺🇸 ÉTATS-UNIS (18 Thèmes)", tickers_exclus_ref=["IBIT"])
    df_eu, fig_eu = detecter_rotation_et_prix_v23(thematiques_europe, "🇪🇺 EUROPE (16 Thèmes)")
    df_top5 = top5_actions_rapide()

# 1. Alertes
st.subheader("🚨 Alertes Actualités Financières à Fort Impact")
if not df_alertes.empty:
    st.dataframe(df_alertes, use_container_width=True, hide_index=True)
else:
    st.info("Aucune alerte majeure détectée dans le flux immédiat.")

# 2. Flux Globaux
st.subheader("🌐 Flux Globaux (Clôture-à-Clôture)")
st.info(f"**{regime_global}** — {explication_global}")
st.dataframe(df_global.drop(columns=["Code"]), use_container_width=True, hide_index=True)

# 3. Graphiques & Tableaux par zone (Onglets adaptés au mobile et PC)
st.subheader("🎯 Corrélation Rotation (Médiane pure) & Prix Réels (J-3 ➔ J-2 ➔ Hier ➔ Aujourd'hui)")
tab_us, tab_eu, tab_actions = st.tabs(["🇺🇸 Thématiques US (18)", "🇪🇺 Thématiques Europe (16)", "🏦 Top 5 Leaders Thématiques"])

with tab_us:
    st.plotly_chart(fig_us, use_container_width=True)
    st.dataframe(df_us, use_container_width=True, hide_index=True)

with tab_eu:
    st.plotly_chart(fig_eu, use_container_width=True)
    st.dataframe(df_eu, use_container_width=True, hide_index=True)

with tab_actions:
    st.markdown("**Actions thématiques enregistrant les plus gros afflux acheteurs aujourd'hui :**")
    if not df_top5.empty:
        st.dataframe(df_top5, use_container_width=True, hide_index=True)
    else:
        st.write("Aucun pic acheteur marqué aujourd'hui.")
