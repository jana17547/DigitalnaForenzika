
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

from mailtrace import charts, indicators, network, stats
from mailtrace.data import load_archive, select_period
from mailtrace.integrity import is_unchanged
from mailtrace.parser import normalize_address


DEFAULT_ARCHIVE = sys.argv[1] if len(sys.argv) > 1 else \
    Path(__file__).parent / "data" / "synthetic" / "gmail_takeout_sinteticki.mbox"

st.set_page_config(page_title="MailTrace", layout="wide")


@st.cache_data(show_spinner="Učitavanje arhive ...")
def load(path, owner):
    return load_archive(path, owner or None)


# --- bočna traka: izbor arhive i perioda ---
with st.sidebar:
    st.header("MailTrace")
    path = st.text_input("Putanja do arhive (.mbox ili .eml)", str(DEFAULT_ARCHIVE))
    owner_input = st.text_input("Vlasnik naloga (opciono)")

archive = path.strip().strip('"')      # putanja bez razmaka i navodnika ("Copy as path")
try:
    df, owner, evidence_hash = load(archive, owner_input.strip())
except (FileNotFoundError, ValueError) as error:
    st.error(f"Arhiva ne može da se otvori: {error}")
    st.stop()

if df.attrs.get("skipped"):
    st.warning(f"{df.attrs['skipped']} poruka nije moglo da se pročita (oštećen zapis) i nisu u analizi.")

owner_key = normalize_address(owner)
first_day, last_day = df["day"].min(), df["day"].max()

with st.sidebar:
    period = st.date_input("Period", (first_day, last_day), min_value=first_day, max_value=last_day,
                           format="DD.MM.YYYY")
    include_spam = st.checkbox("Uključi Spam poruke", value=True)

if len(period) != 2:
    st.info("Izaberite i kraj perioda.")
    st.stop()

start, end = period
selected = select_period(df, start, end, include_spam)

st.title("Analiza email komunikacije")
st.caption(f"Vlasnik naloga: **{owner}** · Period: **{start:%d.%m.%Y} – {end:%d.%m.%Y}**")

if selected.empty:
    st.warning("U izabranom periodu nema poruka.")
    st.stop()

tab_overview, tab_activity, tab_network, tab_findings, tab_integrity = st.tabs(
    ["Pregled", "Aktivnost", "Mreža", "Nalazi", "Integritet"])

# --- Pregled ---
with tab_overview:
    s = stats.summary(selected)
    cols = st.columns(4)
    cols[0].metric("Poruka", s["poruka"])
    cols[1].metric("Poslato", s["poslato"])
    cols[2].metric("Primljeno", s["primljeno"])
    cols[3].metric("Sa prilozima", s["sa_prilozima"])
    st.caption(f"Prva poruka: {s['prva']:%d.%m.%Y %H:%M} · Poslednja: {s['poslednja']:%d.%m.%Y %H:%M}")

    st.subheader("Korespondenti")
    st.dataframe(stats.contacts(selected, owner_key))

    st.subheader("Domeni")
    domains = stats.domains(selected, owner_key)
    st.pyplot(charts.domain_chart(domains))

# --- Aktivnost ---
with tab_activity:
    st.pyplot(charts.bar_chart(stats.by_hour(selected), "Poruke po satima", "sat"))
    st.pyplot(charts.bar_chart(stats.by_weekday(selected), "Poruke po danima u nedelji", "dan"))
    st.pyplot(charts.bar_chart(stats.by_day_of_month(selected), "Poruke po danima u mesecu", "dan u mesecu"))
    st.pyplot(charts.bar_chart(stats.by_month(selected), "Poruke po mesecima", "mesec"))

    only_sent = st.checkbox("Kalendar samo za poslate poruke", value=True)
    calendar_data = selected[selected["direction"] == "poslato"] if only_sent else selected
    st.pyplot(charts.calendar_heatmap(stats.daily_counts(calendar_data, start, end)))

# --- Mreža ---
with tab_network:
    graph = network.build_graph(selected)
    info = network.graph_summary(graph)
    cols = st.columns(4)
    for col, (name, value) in zip(cols, info.items()):
        col.metric(name.capitalize(), value)
    top = st.slider("Broj kontakata na grafu", 5, 40, 20)
    st.pyplot(charts.network_chart(graph, owner_key, top))
    st.subheader("Najjače veze")
    st.dataframe(pd.DataFrame(network.top_edges(graph)), hide_index=True)

# --- Nalazi ---
with tab_findings:
    st.caption("Indikatori označavaju poruke koje treba dodatno proveriti – nisu dokaz.")
    findings = indicators.evaluate(selected)
    counts = findings["pravilo"].value_counts()
    cols = st.columns(3)
    for col, rule in zip(cols, ["DATE_PRIJEM", "AUTENTIFIKACIJA", "REPLY_TO"]):
        col.metric(rule, int(counts.get(rule, 0)))
    st.dataframe(findings, hide_index=True)

# --- Integritet ---
with tab_integrity:
    st.markdown(f"**Arhiva:** `{path}`")
    st.markdown(f"**SHA-256 pri učitavanju:** `{evidence_hash}`")
    st.metric("Poruka u arhivi", len(df))
    st.metric("Identičnih kopija (ne broje se u analizi)", int(df["duplicate"].sum()))
    if st.button("Proveri da li je arhiva promenjena"):
        if is_unchanged(archive, evidence_hash):
            st.success("Heš je isti – arhiva nije menjana.")
        else:
            st.error("Heš se razlikuje – arhiva je promenjena posle učitavanja!")
