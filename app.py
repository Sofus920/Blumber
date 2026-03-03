import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import feedparser
import urllib.parse
import requests
import time
import json
import os
import pandas as pd

# --- OVERSÆTTER FUNKTION ---


def find_ticker(søgeord):
    søgeord = søgeord.strip()
    try:
        url = f"https://query2.finance.yahoo.com/v1/finance/search?q={urllib.parse.quote(søgeord)}"
        headers = {'User-Agent': 'Mozilla/5.0'}
        svar = requests.get(url, headers=headers)
        data = svar.json()
        if 'quotes' in data and len(data['quotes']) > 0:
            for quote in data['quotes']:
                if quote.get('symbol', '').endswith('.CO'):
                    return quote['symbol']
            return data['quotes'][0]['symbol']
    except:
        pass
    return søgeord.upper()


def formatér_tal(tal):
    if tal is None or tal == 'N/A':
        return "N/A"
    try:
        tal = float(tal)
        if tal >= 1e12:
            return f"{tal/1e12:.2f}T"
        if tal >= 1e9:
            return f"{tal/1e9:.2f} mia."
        if tal >= 1e6:
            return f"{tal/1e6:.2f} mio."
        return str(round(tal, 2))
    except:
        return str(tal)


def formatér_pct(tal):
    if tal is None or tal == 'N/A':
        return "N/A"
    try:
        return f"{float(tal) * 100:.2f}%"
    except:
        return "N/A"


# --- FAVORIT SYSTEM ---
FAVORIT_FIL = "favoritter.json"


def hent_favoritter():
    if os.path.exists(FAVORIT_FIL):
        with open(FAVORIT_FIL, "r") as f:
            return json.load(f)
    return []


def gem_favorit(ticker):
    favs = hent_favoritter()
    if ticker not in favs:
        favs.append(ticker)
        with open(FAVORIT_FIL, "w") as f:
            json.dump(favs, f)


def fjern_favorit(ticker):
    favs = hent_favoritter()
    if ticker in favs:
        favs.remove(ticker)
        with open(FAVORIT_FIL, "w") as f:
            json.dump(favs, f)


# Opsætning af siden
st.set_page_config(page_title="Min Mini-Bloomberg", layout="wide")
st.title("📈 Mit Finansielle Dashboard")

# ---------------- MENU (Sidebar) ----------------
st.sidebar.header("🔍 Søg & Indstillinger")

favoritter = hent_favoritter()
valgt_fav = st.sidebar.selectbox(
    "⭐ Mine Favoritter", ["(Ingen valgt)"] + favoritter)
standard_søg = valgt_fav if valgt_fav != "(Ingen valgt)" else "Novo Nordisk"

bruger_input = st.sidebar.text_input(
    "Søg på virksomhed (f.eks. Apple, Vestas)", standard_søg)
ticker = find_ticker(bruger_input)
st.sidebar.caption(f"Systemet fandt tickerkoden: **{ticker}**")

col_fav1, col_fav2 = st.sidebar.columns(2)
if col_fav1.button("Gem ⭐"):
    gem_favorit(ticker)
    st.rerun()
if col_fav2.button("Fjern ❌"):
    fjern_favorit(ticker)
    st.rerun()

periode = st.sidebar.selectbox(
    "Vælg tidsperiode", ["1mo", "3mo", "6mo", "1y", "5y", "max"], index=3)

st.sidebar.markdown("---")
st.sidebar.header("📊 Teknisk Analyse")
vis_sma20 = st.sidebar.checkbox("Vis SMA 20 (Kortsigtet trend)", value=True)
vis_sma50 = st.sidebar.checkbox(
    "Vis SMA 50 (Mellemlangsigtet trend)", value=False)
vis_sma200 = st.sidebar.checkbox("Vis SMA 200 (Langsigtet trend)", value=False)
vis_rsi = st.sidebar.checkbox("Vis RSI (Relativ Styrke Indeks)", value=True)

st.sidebar.markdown("---")
st.sidebar.header("📐 Avancerede Værktøjer")
vis_fibo = st.sidebar.checkbox("Vis Fibonacci Retracement (Auto)", value=False)
if vis_fibo:
    fibo_retning = st.sidebar.radio(
        "Vælg Fibonacci-retning:", ["Bund til Top (Finder Støtte)", "Top til Bund (Finder Modstand)"])
vis_elliott = st.sidebar.checkbox(
    "Vis Elliott Wave Helper (Auto Pivots)", value=False)

# ---------------- HOVEDDEL ----------------
try:
    aktie = yf.Ticker(ticker)
    hist = aktie.history(period=periode)

    if not hist.empty:
        info = aktie.info
        valuta = info.get('currency', '')
        sidste_luk = hist['Close'].iloc[-1]
        start_kurs = hist['Close'].iloc[0]
        udvikling = ((sidste_luk - start_kurs) / start_kurs) * 100

        # --- FANER ---
        tab1, tab2, tab3 = st.tabs(
            ["📊 Kurs & Dashboard", "💼 Analytikere & Ejerskab", "📚 Nøgletal & Indtjening (Surprises)"])

        # ==========================================
        # FANE 1: Det velkendte Dashboard
        # ==========================================
        with tab1:
            st.subheader(f"Data for {ticker}")

            markedsværdi = formatér_tal(info.get('marketCap'))
            if markedsværdi != "N/A":
                markedsværdi = f"{markedsværdi} {valuta}"
            pe_værdi = info.get('trailingPE', 'N/A')

            udbytte_rate = info.get('dividendRate')
            if udbytte_rate and udbytte_rate != 'N/A':
                manuel_yield = (udbytte_rate / sidste_luk) * 100
                udbytte_pct = f"{manuel_yield:.2f}%"
                udbytte_beløb = f"{udbytte_rate} {valuta}"
            else:
                udbytte_pct, udbytte_beløb = "N/A", None

            vækst = info.get('revenueGrowth')
            margin = info.get('profitMargins')
            if vækst is not None and margin is not None:
                rule_of_40_score = (vækst * 100) + (margin * 100)
                r40_tekst = f"{rule_of_40_score:.2f} 🔥" if rule_of_40_score >= 40 else f"{rule_of_40_score:.2f}"
            else:
                r40_tekst = "N/A"

            kol1, kol2, kol3, kol4, kol5 = st.columns(5)
            kol1.metric(
                "Seneste Kurs", f"{sidste_luk:.2f} {valuta}", f"{udvikling:.2f}% i perioden")
            kol2.metric("Markedsværdi", f"{markedsværdi}")
            if pe_værdi != 'N/A':
                kol3.metric("P/E Værdi", f"{pe_værdi:.2f}")
            else:
                kol3.metric("P/E", "N/A")
            if udbytte_beløb:
                kol4.metric("Udbytte %", udbytte_pct,
                            udbytte_beløb, delta_color="off")
            else:
                kol4.metric("Udbytte", "N/A")
            kol5.metric("Rule of 40", r40_tekst,
                        "Mål: > 40", delta_color="off")

            st.markdown("---")

            # GRAF
            if vis_rsi:
                fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                                    vertical_spacing=0.03, row_heights=[0.75, 0.25])
            else:
                fig = make_subplots(rows=1, cols=1)

            fig.add_trace(go.Candlestick(
                x=hist.index, open=hist['Open'], high=hist['High'], low=hist['Low'], close=hist['Close'], name="Kurs"), row=1, col=1)

            if vis_sma20:
                fig.add_trace(go.Scatter(x=hist.index, y=hist['Close'].rolling(20).mean(
                ), mode='lines', name='SMA 20', line=dict(color='cyan', width=2)), row=1, col=1)
            if vis_sma50:
                fig.add_trace(go.Scatter(x=hist.index, y=hist['Close'].rolling(50).mean(
                ), mode='lines', name='SMA 50', line=dict(color='orange', width=2)), row=1, col=1)
            if vis_sma200:
                fig.add_trace(go.Scatter(x=hist.index, y=hist['Close'].rolling(200).mean(
                ), mode='lines', name='SMA 200', line=dict(color='purple', width=2)), row=1, col=1)

            if vis_rsi:
                delta = hist['Close'].diff()
                up = delta.clip(lower=0)
                down = -1 * delta.clip(upper=0)
                rs = up.ewm(com=13, adjust=False).mean() / \
                    down.ewm(com=13, adjust=False).mean()
                hist['RSI'] = 100 - (100 / (1 + rs))
                fig.add_trace(go.Scatter(x=hist.index, y=hist['RSI'], mode='lines', name='RSI', line=dict(
                    color='darkgray', width=1.5)), row=2, col=1)
                fig.add_hline(y=70, row=2, col=1, line_dash="dash",
                              line_color="red", line_width=1)
                fig.add_hline(y=30, row=2, col=1, line_dash="dash",
                              line_color="green", line_width=1)
                fig.update_yaxes(title_text="RSI", range=[
                                 0, 100], row=2, col=1)

            if vis_fibo:
                max_pris = hist['High'].max()
                min_pris = hist['Low'].min()
                diff = max_pris - min_pris
                if "Bund til Top" in fibo_retning:
                    niveauer = {"0% (Top)": max_pris, "23.6%": max_pris - 0.236 * diff, "38.2%": max_pris - 0.382 *
                                diff, "50%": max_pris - 0.5 * diff, "61.8%": max_pris - 0.618 * diff, "100% (Bund)": min_pris}
                else:
                    niveauer = {"0% (Bund)": min_pris, "23.6%": min_pris + 0.236 * diff, "38.2%": min_pris + 0.382 *
                                diff, "50%": min_pris + 0.5 * diff, "61.8%": min_pris + 0.618 * diff, "100% (Top)": max_pris}
                for label, pris in niveauer.items():
                    fig.add_hline(y=pris, row=1, col=1, line_dash="dot", line_color="gray",
                                  line_width=1, annotation_text=f"{label} - {pris:.2f}")

            if vis_elliott:
                vindue = 21
                hist['Pivot_High'] = hist['High'][hist['High'] ==
                                                  hist['High'].rolling(window=vindue, center=True).max()]
                hist['Pivot_Low'] = hist['Low'][hist['Low'] ==
                                                hist['Low'].rolling(window=vindue, center=True).min()]
                fig.add_trace(go.Scatter(x=hist.index, y=hist['Pivot_Low'], mode='markers', marker=dict(
                    color='lime', symbol='triangle-up', size=14, line=dict(color='black', width=1)), name='Wave Bund'), row=1, col=1)
                fig.add_trace(go.Scatter(x=hist.index, y=hist['Pivot_High'], mode='markers', marker=dict(
                    color='red', symbol='triangle-down', size=14, line=dict(color='black', width=1)), name='Wave Top'), row=1, col=1)

            fig.update_layout(margin=dict(l=0, r=0, t=30, b=0),
                              height=700 if vis_rsi else 600, dragmode='pan')
            fig.update_xaxes(rangeslider_visible=False)
            tegne_konfiguration = {'modeBarButtonsToAdd': [
                'drawline', 'drawopenpath', 'eraseshape'], 'displayModeBar': True, 'displaylogo': False}
            st.plotly_chart(fig, use_container_width=True,
                            config=tegne_konfiguration)

            # NYHEDER
            st.markdown("---")
            st.subheader("📰 Seneste Nyheder")
            try:
                firma_navn = info.get('shortName', ticker)
                søge_navn = firma_navn.split(
                    ' A/S')[0].split(',')[0].split(' Inc')[0].replace(" B", "").replace(" A", "").strip()
            except:
                søge_navn = bruger_input

            query = urllib.parse.quote_plus(f'"{søge_navn}" when:7d')
            svar_dk = requests.get(
                f"https://news.google.com/rss/search?q={query}&hl=da&gl=DK&ceid=DK:da", headers={'User-Agent': 'Mozilla/5.0'})
            svar_us = requests.get(
                f"https://news.google.com/rss/search?q={query}&hl=en&gl=US&ceid=US:en", headers={'User-Agent': 'Mozilla/5.0'})
            feed_dk, feed_us = feedparser.parse(
                svar_dk.content), feedparser.parse(svar_us.content)

            alle_nyheder, sete_titler = [], set()
            forbudte_ord = ['norge', 'norsk', 'aksje', 'aksjer', 'jobb',
                            'stilling', 'farmasøytisk', 'nattevakt', 'resepsjon', 'utbytte']
            forbudte_domæner = ['.no/', 'linkedin.com',
                                'jobsearch', 'jobb', 'finansavisen', 'e24', 'hegnar']

            for artikel in feed_dk.entries + feed_us.entries:
                titel, link = artikel.title, artikel.link.lower()
                ren_titel = titel.rsplit(
                    ' - ', 1)[0] if ' - ' in titel else titel
                udgiver = titel.rsplit(
                    ' - ', 1)[1] if ' - ' in titel else 'Nyhed'

                if any(d in link for d in forbudte_domæner) or any(o in ren_titel.lower() or o in udgiver.lower() for o in forbudte_ord):
                    continue
                if ren_titel not in sete_titler:
                    sete_titler.add(ren_titel)
                    if hasattr(artikel, 'published_parsed') and artikel.published_parsed:
                        alle_nyheder.append({'titel': ren_titel, 'link': artikel.link,
                                            'udgiver': udgiver, 'dato_obj': artikel.published_parsed})

            sorterede_nyheder = sorted(
                alle_nyheder, key=lambda x: x['dato_obj'], reverse=True)
            if sorterede_nyheder:
                for nyhed in sorterede_nyheder[:10]:
                    pæn_dato = time.strftime(
                        "%d. %b %Y - kl. %H:%M", nyhed['dato_obj'])
                    st.markdown(f"**[{nyhed['titel']}]({nyhed['link']})**")
                    st.caption(f"Kilde: {nyhed['udgiver']} | 📅 {pæn_dato}")
            else:
                st.info(f"Ingen friske nyheder fundet for '{søge_navn}'.")

        # ==========================================
        # FANE 2: Analytikere, Estimater & Ejerskab
        # ==========================================
        with tab2:
            st.subheader("💼 Wall Streets Forventninger & Konsensus")
            st.markdown("---")

            antal_analytikere = info.get('numberOfAnalystOpinions', 'N/A')
            gns_kursmål = info.get('targetMeanPrice', 'N/A')
            højt_kursmål = info.get('targetHighPrice', 'N/A')
            lavt_kursmål = info.get('targetLowPrice', 'N/A')

            anb_en = info.get('recommendationKey', 'none').lower()
            oversæt_anbefaling = {"strong_buy": "Stærkt Køb 🚀", "buy": "Køb 🟢", "hold": "Hold 🟡",
                                  "underperform": "Underperform 🟠", "sell": "Sælg 🔴", "strong_sell": "Stærkt Sælg 🛑", "none": "N/A"}

            col_a1, col_a2, col_a3, col_a4 = st.columns(4)
            col_a1.metric("Analytiker Konsensus", oversæt_anbefaling.get(
                anb_en, anb_en.capitalize()), delta_color="off")
            col_a2.metric("Antal Analytikere",
                          antal_analytikere, delta_color="off")
            if gns_kursmål != 'N/A':
                col_a3.metric("Gns. Kursmål", f"{gns_kursmål:.2f} {valuta}",
                              f"{((gns_kursmål - sidste_luk) / sidste_luk) * 100:.2f}% potentiale")
            else:
                col_a3.metric("Gns. Kursmål", "N/A")
            col_a4.metric("Højeste / Laveste Mål", f"{højt_kursmål:.2f}" if højt_kursmål != 'N/A' else "N/A",
                          f"Lavest: {lavt_kursmål:.2f}" if lavt_kursmål != 'N/A' else "", delta_color="off")

            st.markdown("---")
            col_ejer, col_est = st.columns([1, 1])
            with col_ejer:
                st.subheader("👥 Ejerskabsfordeling")
                insider_pct, inst_pct = info.get(
                    'heldPercentInsiders'), info.get('heldPercentInstitutions')
                if insider_pct is not None and inst_pct is not None:
                    insider_pct, inst_pct = round(
                        insider_pct * 100, 2), round(inst_pct * 100, 2)
                    public_pct = round(max(0, 100 - insider_pct - inst_pct), 2)
                    fig_pie = go.Figure(data=[go.Pie(labels=['Insidere (Direktion)', 'Institutioner (Fonde)', 'Private (Public Float)'], values=[
                                        insider_pct, inst_pct, public_pct], hole=.4, marker_colors=['#ff9900', '#3366cc', '#109618'])])
                    fig_pie.update_layout(margin=dict(
                        t=30, b=0, l=0, r=0), height=350)
                    st.plotly_chart(fig_pie, use_container_width=True)
                else:
                    st.info("Ejerskabsdata er ikke tilgængelig for denne aktie.")

            with col_est:
                st.subheader("📈 Indtjening & Forventet Vækst")
                eps_nu, eps_fremtid = info.get(
                    'trailingEps', 'N/A'), info.get('forwardEps', 'N/A')
                st.metric("EPS (De seneste 12 mdr.)",
                          f"{eps_nu} {valuta}" if eps_nu != 'N/A' else "N/A", delta_color="off")
                if eps_nu != 'N/A' and eps_fremtid != 'N/A' and eps_nu > 0:
                    st.metric("Forventet EPS (Næste år konsensus)",
                              f"{eps_fremtid} {valuta}", f"Forventet vækst: {((eps_fremtid - eps_nu) / eps_nu) * 100:.2f}%")
                else:
                    st.metric("Forventet EPS (Næste år konsensus)", "N/A")

                col_e1, col_e2 = st.columns(2)
                col_e1.metric("Seneste Indtjeningsvækst (Q/Q)",
                              formatér_pct(info.get('earningsGrowth')))
                col_e2.metric("Seneste Omsætningsvækst (Q/Q)",
                              formatér_pct(info.get('revenueGrowth')))

        # ==========================================
        # FANE 3: Nøgletal & Indtjeningsoverraskelser
        # ==========================================
        with tab3:
            st.subheader("📊 Dybdegående Nøgletal (Fundamentals)")
            st.write(
                "Her finder du virksomhedens vigtigste nøgletal for værdiansættelse, lønnsomhed og sundhed.")
            st.markdown("---")

            col_val, col_prof, col_health = st.columns(3)

            # Værdiansættelse
            with col_val:
                st.markdown("**💰 Værdiansættelse**")
                st.write(
                    f"**Trailing P/E:** {formatér_tal(info.get('trailingPE'))}")
                st.write(
                    f"**Forward P/E:** {formatér_tal(info.get('forwardPE'))}")
                st.write(
                    f"**PEG Ratio (5 år):** {formatér_tal(info.get('pegRatio'))}")
                st.write(
                    f"**Price to Book (P/B):** {formatér_tal(info.get('priceToBook'))}")
                st.write(
                    f"**EV / EBITDA:** {formatér_tal(info.get('enterpriseToEbitda'))}")

            # Lønnsomhed
            with col_prof:
                st.markdown("**📈 Lønnsomhed (Profitability)**")
                st.write(
                    f"**Bruttomargin (Gross):** {formatér_pct(info.get('grossMargins'))}")
                st.write(
                    f"**Driftsmargin (Operating):** {formatér_pct(info.get('operatingMargins'))}")
                st.write(
                    f"**Overskudsgrad (Profit):** {formatér_pct(info.get('profitMargins'))}")
                st.write(
                    f"**ROA (Afkast af aktiver):** {formatér_pct(info.get('returnOnAssets'))}")
                st.write(
                    f"**ROE (Afkast af egenkapital):** {formatér_pct(info.get('returnOnEquity'))}")

            # Finansiel Sundhed
            with col_health:
                st.markdown("**🏥 Finansiel Sundhed**")
                st.write(
                    f"**Gæld / Egenkapital (Debt/Eq):** {formatér_tal(info.get('debtToEquity'))}")
                st.write(
                    f"**Current Ratio:** {formatér_tal(info.get('currentRatio'))}")
                st.write(
                    f"**Quick Ratio:** {formatér_tal(info.get('quickRatio'))}")
                st.write(
                    f"**Kontanter pr. aktie:** {formatér_tal(info.get('totalCashPerShare'))} {valuta}")
                st.write(
                    f"**Frit Cash Flow (FCF):** {formatér_tal(info.get('freeCashflow'))} {valuta}")

            st.markdown("---")
            st.subheader("🎯 Indtjeningsoverraskelser (Beat vs. Missed)")
            st.write("Sammenligning af analytikernes EPS-estimat (tom cirkel) med virksomhedens faktiske resultat (udfyldt cirkel) for de seneste kvartaler.")

            # --- NYT: Beat/Miss Plotly Graf ---
            try:
                indtjening = aktie.earnings_dates
                if indtjening is not None and not indtjening.empty:
                    # Vi fjerner tidszonen for at undgå fejl i Plotly, og tager de seneste 4 afsluttede kvartaler
                    indtjening.index = indtjening.index.tz_localize(None)
                    historik = indtjening.dropna(
                        subset=['Reported EPS', 'EPS Estimate']).copy()
                    historik = historik.sort_index().tail(4)

                    if not historik.empty:
                        fig_eps = go.Figure()

                        # Definerer farver (Grøn for beat, Rød for miss)
                        farver = ['#109618' if r >= e else '#dc3912' for r, e in zip(
                            historik['Reported EPS'], historik['EPS Estimate'])]
                        x_labels = historik.index.strftime(
                            'Q%q %Y')  # Format: Q3 2025

                        # Estimatet (tom grå cirkel)
                        fig_eps.add_trace(go.Scatter(
                            x=x_labels, y=historik['EPS Estimate'], mode='markers',
                            name='Konsensus Estimat',
                            marker=dict(symbol='circle-open',
                                        size=16, color='gray', line_width=2)
                        ))

                        # Faktisk (udfyldt grøn/rød cirkel)
                        fig_eps.add_trace(go.Scatter(
                            x=x_labels, y=historik['Reported EPS'], mode='markers',
                            name='Faktisk Resultat',
                            marker=dict(symbol='circle', size=14, color=farver)
                        ))

                        # Tilføj en stiplet nul-linje, hvis resultaterne krydser 0
                        min_y = min(historik['Reported EPS'].min(
                        ), historik['EPS Estimate'].min())
                        if min_y < 0:
                            fig_eps.add_hline(
                                y=0, line_dash="dash", line_color="gray", line_width=1)

                        fig_eps.update_layout(margin=dict(t=40, b=20, l=0, r=0), height=350,
                                              legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
                        st.plotly_chart(fig_eps, use_container_width=True)
                    else:
                        st.info(
                            "Ingen historisk data om kvartalsindtjening fundet for denne aktie.")
                else:
                    st.info(
                        "Ingen historisk data om kvartalsindtjening fundet for denne aktie.")
            except:
                st.info(
                    "Kunne ikke hente historisk data om indtjeningsoverraskelser for denne aktie.")

    else:
        st.warning(
            f"Ingen kursdata fundet. Yahoos server kunne ikke genkende '{bruger_input}'.")

except Exception as e:
    st.error(f"Der opstod en fejl: {e}")
