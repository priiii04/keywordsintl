from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))

import pandas as pd
import plotly.express as px
import streamlit as st
from collectors.trends import timeline, related, regions, resolve_title
from intelligence.analyzer import flatten_related, metrics, momentum, intent_share, keyword_gap, confidence

st.set_page_config(page_title="Title Search Intelligence",page_icon="◉",layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.4rem;max-width:1500px}
.card{padding:18px 22px;border:1px solid #29303c;border-radius:18px;background:#121721;margin-bottom:16px}
.note{opacity:.7;font-size:.88rem}
[data-testid="stMetric"]{background:#171C26;border:1px solid #29303c;padding:14px;border-radius:14px}
</style>""",unsafe_allow_html=True)
st.markdown('<div class="card"><h1>Title Search Intelligence <span style="opacity:.45">V1.1 Accuracy</span></h1><div class="note">Topic-resolved title comparison, search intent, rising queries and regional demand.</div></div>',unsafe_allow_html=True)

try: API_KEY=st.secrets["SERPAPI_KEY"]
except Exception: API_KEY=""

with st.sidebar:
    st.header("Analysis controls")
    region=st.selectbox("Region",["India","Tamil Nadu","Worldwide","United States","United Kingdom","UAE","Singapore"])
    duration=st.selectbox("Duration",["Past 24 hours","Past 7 days","Past 30 days","Past 90 days","Past 12 months"],index=2)
    st.caption("Compare 1–5 titles. The app tries to resolve each title to a Google Trends film/TV topic first.")
    titles_text=st.text_area("Titles","Parimala & Co\nMaa Behen",height=150)
    titles=[x.strip() for x in titles_text.splitlines() if x.strip()][:5]
    platforms_text=st.text_area("Platforms — optional, same line order","ZEE5\nNetflix",height=110)
    platforms=[x.strip() for x in platforms_text.splitlines()]
    analyse=st.button("Analyse titles",type="primary",use_container_width=True)

if not API_KEY:
    st.error("SERPAPI_KEY is not detected in Streamlit Secrets."); st.stop()
if not analyse and "title_result_v11" not in st.session_state:
    st.info("Enter up to five titles and press **Analyse titles**."); st.stop()

if analyse:
    if not titles: st.error("Enter at least one title."); st.stop()
    with st.spinner("Resolving titles and collecting Google Trends intelligence…"):
        try:
            resolved={t:resolve_title(API_KEY,t) for t in titles}
            queries=[resolved[t]["query"] for t in titles]
            raw=timeline(API_KEY,queries,region,duration)
            # API timeline keys normally echo query tokens. Map by position if needed.
            value_cols=[c for c in raw.columns if c!="date"]
            rename={}
            for i,t in enumerate(titles):
                q=resolved[t]["query"]
                if q in value_cols: rename[q]=t
                elif i<len(value_cols): rename[value_cols[i]]=t
            tdf=raw.rename(columns=rename)
            related_map={t:flatten_related(related(API_KEY,resolved[t]["query"],region,duration)) for t in titles}
            region_rows=regions(API_KEY,queries,region,duration)
            st.session_state["title_result_v11"]={"titles":titles,"platforms":platforms,"timeline":tdf,
                "related":related_map,"regions":region_rows,"resolved":resolved,
                "region":region,"duration":duration}
        except Exception as e:
            st.error(f"Analysis failed: {e}"); st.stop()

R=st.session_state["title_result_v11"]
titles=R["titles"]; tdf=R["timeline"]; related_map=R["related"]; resolved=R["resolved"]
platforms=R["platforms"]+[""]*5
platform_map={t:platforms[i] if i<len(platforms) else "" for i,t in enumerate(titles)}
mets={t:metrics(tdf,t) for t in titles}
scores={t:momentum(mets[t],related_map[t]) for t in titles}
conf={t:confidence(resolved[t]["resolved"],mets[t]) for t in titles}

st.subheader("Title Resolution & Data Confidence")
resdf=pd.DataFrame([{"Entered title":t,"Compared as":resolved[t]["label"],
    "Resolution":resolved[t]["type"],"Mode":"Google Trends topic" if resolved[t]["resolved"] else "Raw search term",
    "Data confidence":conf[t],"Non-zero timeline coverage %":round(mets[t]["nonzero_share"],1)}
    for t in titles])
st.dataframe(resdf,use_container_width=True,hide_index=True)
if any(not resolved[t]["resolved"] for t in titles):
    st.warning("One or more titles could not be confidently resolved to a film/TV topic. Those titles are compared as raw search terms and should be interpreted with extra caution.")

st.subheader("Relative Audience Interest Comparison")
leader=max(titles,key=lambda t:mets[t]["avg"])
eligible_growth=[t for t in titles if mets[t]["growth"] is not None]
fast=max(eligible_growth,key=lambda t:mets[t]["growth"]) if eligible_growth else None
sustained=max(titles,key=lambda t:(mets[t]["nonzero_share"],mets[t]["avg"]))
cols=st.columns(4)
cols[0].metric("Highest relative interest",leader,f'{mets[leader]["avg"]:.1f} avg index')
cols[1].metric("Strongest recent momentum",fast or "No stable baseline",
               mets[fast]["growth_label"] if fast else "Low-base data")
cols[2].metric("Most sustained interest",sustained,f'{mets[sustained]["nonzero_share"]:.0f}% non-zero coverage')
cols[3].metric("Titles compared",len(titles))

if not tdf.empty:
    cdf=tdf.copy(); cdf["date"]=pd.to_datetime(cdf["date"],errors="coerce")
    cdf=cdf.dropna(subset=["date"]).sort_values("date")
    usable=[t for t in titles if t in cdf.columns]
    long=cdf.melt(id_vars="date",value_vars=usable,var_name="Title",value_name="Interest")
    fig=px.line(long,x="date",y="Interest",color="Title")
    fig.update_traces(line_width=2.5)
    fig.update_layout(height=450,hovermode="x unified",xaxis_title="",
        yaxis_title="Relative Google Trends interest (0–100)",legend_title="")
    fig.update_xaxes(nticks=8,tickformat="%d %b" if R["duration"]!="Past 24 hours" else "%I %p")
    fig.update_yaxes(range=[0,105])
    st.plotly_chart(fig,use_container_width=True)
st.info("This is one shared Google Trends comparison scale. 100 is the peak popularity in this selected comparison, period and geography — not 100 searches. Lower lines may be compressed when one title has a much larger peak.")

summary=pd.DataFrame([{"Title":t,"Competitor / platform":platform_map[t] or "Not set",
    "Average relative interest":round(mets[t]["avg"],1),"Peak index":round(mets[t]["peak"],1),
    "Recent change":mets[t]["growth_label"],"Momentum / 100":scores[t],
    "Confidence":conf[t]} for t in titles])
st.dataframe(summary,use_container_width=True,hide_index=True)
st.caption("Growth is withheld when the earlier-period average is below 3 index points; the dashboard shows Low-base surge instead of an inflated percentage. Momentum is an internal analytical score, not a Google metric.")

st.subheader("Title Intelligence")
tabs=st.tabs(titles)
for tab,t in zip(tabs,titles):
    with tab:
        st.markdown(f"### {t} · {platform_map[t] or 'Platform not set'}")
        st.caption(f'Compared as: {resolved[t]["label"]} · {resolved[t]["type"]} · Confidence: {conf[t]}')
        rows=related_map[t]
        a,b=st.columns([1.45,1])
        with a:
            st.write("**Related and rising queries**")
            if rows:
                st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True,
                    column_config={"query":"Query","bucket":"Trend type","value":"Trend value","intent":"Inferred intent"})
            else: st.caption("No related-query rows returned.")
        with b:
            st.write("**Audience curiosity stage**")
            ish=intent_share(rows)
            if not ish.empty:
                ifig=px.bar(ish,x="Query-intent share %",y="Intent",orientation="h")
                ifig.update_layout(height=330,xaxis_title="Query-intent share %",yaxis_title="")
                st.plotly_chart(ifig,use_container_width=True)
                st.info(f'Primary inferred search state: **{ish.iloc[0]["Intent"]}**')
            else: st.caption("Not enough query data to infer intent.")
        if resolved[t]["suggestions"]:
            with st.expander("Google Trends resolution candidates"):
                st.json(resolved[t]["suggestions"])

st.subheader("Keyword Opportunity Gap")
gaps=keyword_gap(related_map)
if gaps:
    gapdf=pd.DataFrame(gaps); target=st.selectbox("Find competitor keyword gaps for",titles)
    st.dataframe(gapdf[gapdf["Target"]==target].drop(columns=["Target"]),use_container_width=True,hide_index=True)
    st.info("These are rising queries around compared titles but absent from the selected title's collected related-query set. They are research/content opportunities, not guaranteed SEO wins.")
else: st.caption("No clear cross-title query gaps were found.")

st.subheader("Regional Demand")
if R["regions"]:
    st.dataframe(pd.DataFrame(R["regions"]),use_container_width=True,hide_index=True)
    st.caption("Regional values are relative Google Trends indices, not exact search volumes.")
else: st.caption("No regional breakdown was returned.")

st.subheader("What changed?")
for t in titles:
    rising=[r for r in related_map[t] if r["bucket"]=="Rising"]
    intents=pd.Series([r["intent"] for r in rising]).value_counts() if rising else pd.Series(dtype=int)
    theme=intents.index[0] if len(intents) else "no dominant rising-query intent"
    change=mets[t]["growth_label"]
    st.markdown(f"**{t}:** Recent change: **{change}**. Strongest inferred intent among rising queries: **{theme}**. Data confidence: **{conf[t]}**.")

st.caption("Title Search Intelligence V1.1 Accuracy · Google Trends relative-interest analysis · Intent, confidence and momentum are analytical models, not Google-provided metrics.")
