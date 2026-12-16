"""Web interface for people who do not program.

Start it with ``metascience app`` (needs ``pip install "metascience[app]"``).
"""

from __future__ import annotations

import streamlit as st

import metascience as ms

st.set_page_config(page_title="metascience", layout="wide")
st.title("metascience")
st.caption("Open access, research integrity and forensic indicators from open scholarly data.")

with st.sidebar:
    st.header("What to analyse")
    ror = st.text_input("ROR id of the institution", help="Find it at https://ror.org")
    country = st.text_input("…or a country code (e.g. ES)", max_chars=2)
    col1, col2 = st.columns(2)
    start = col1.number_input("From", 1900, 2100, 2020)
    end = col2.number_input("To", 1900, 2100, 2024)
    work_type = st.selectbox("Type", ["article", "any", "review", "book-chapter", "preprint"])
    max_works = st.number_input("Maximum works to download", 100, 200_000, 2000, step=500)
    api_key = st.text_input("OpenAlex API key (optional)", type="password")
    run = st.button("Analyse", type="primary")

if run:
    filters = {}
    if country:
        filters["authorships.institutions.country_code"] = country.upper()
    if not ror and not filters:
        st.error("Give a ROR id or a country code.")
        st.stop()
    client = ms.OpenAlexClient(api_key=api_key or None)
    scope = {"ror": ror or None, "years": (int(start), int(end)),
             "types": None if work_type == "any" else work_type,
             "filters": filters or None, "client": client}

    st.subheader("Open access (all works, from OpenAlex counts)")
    st.dataframe(ms.oa_counts(by_year=True, share=True, **scope), width="stretch")

    with st.spinner("Downloading works…"):
        works = ms.fetch_works(max_works=int(max_works), include_abstracts=True, **scope)
    st.success(f"{len(works):,} works downloaded")

    tabs = st.tabs(["Quality", "Open access", "Impact", "Collaboration", "Integrity",
                    "APCs", "AI", "Forensic screen", "Data"])
    with tabs[0]:
        st.dataframe(ms.quality_report(works))
    with tabs[1]:
        st.dataframe(ms.oa_rate(works, by="year", ci=True))
        st.dataframe(ms.license_breakdown(works))
    with tabs[2]:
        st.dataframe(ms.impact_summary(works, by="year"))
    with tabs[3]:
        st.dataframe(ms.collaboration_summary(works, by="year"))
    with tabs[4]:
        st.dataframe(ms.integrity_summary(works, by="year"))
    with tabs[5]:
        st.dataframe(ms.apc_summary(works, by="year"))
    with tabs[6]:
        st.dataframe(ms.ai_disclosure_rate(works, by="year"))
    with tabs[7]:
        st.warning("Signals for human review, not findings of misconduct.")
        screen = ms.forensic_screen(works)
        st.dataframe(screen.assign(signals=screen["signals"].str.join("; ")))
    with tabs[8]:
        st.download_button("Download works (CSV)", works.to_csv(index=False),
                           "works.csv", "text/csv")
        st.download_button("Download full report (HTML)",
                           ms.report_html(works, title="metascience report"),
                           "metascience_report.html", "text/html")

st.divider()
st.caption("Please cite: " + ms.cite())
