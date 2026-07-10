from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))

import pandas as pd
import plotly.express as px
import streamlit as st
from collectors.trends import timeline, related, regions, autocomplete
from intelligence.analyzer import flatten_related, metrics, momentum, intent_share, keyword_gap

st.set_page_config(page_title="Title Search Intelligence",page_icon="◉",layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.4rem;max-width:1500px}
.card{padding:18px 22px;border:1px solid #29303c;border-radius:18px;background:#121721;margin-bottom:16px}
.note{opacity:.7;font-size:.88rem}
[data-testid="stMetric"]{background:#171C26;border:1px solid #29303c;padding:14px;border-radius:14px}
</style>""",unsafe_allow_html=True)
st.markdown('<div class="card"><h1>Title Search Intelligence <span style="opacity:.45">V1</span></h1><div class="note">Compare title demand, audience search intent, rising queries and geographic interest.</div></div>',unsafe_allow_html=True)

try: API_KEY=st.secrets["SERPAPI_KEY"]
except Exception: API_KEY=""

with st.sidebar:
    st.header("Analysis controls")
    region=st.selectbox("Region",["India","Tamil Nadu","Worldwide","United States","United Kingdom","UAE","Singapore"])
    duration=st.selectbox("Duration",["Past 24 hours","Past 7 days","Past 30 days","Past 90 days","Past 12 months"],index=2)
    st.caption("Compare 1–5 titles. Keep exact official title names where possible.")
    titles_text=st.text_area("Titles","Parimala & Co\nMaa Behen",height=150)
    titles=[x.strip() for x in titles_text.splitlines() if x.strip()][:5]
    platforms_text=st.text_area("Platforms — optional, same line order","ZEE5\nNetflix",height=110)
    platforms=[x.strip() for x in platforms_text.splitlines()]
    analyse=st.button("Analyse titles",type="primary",use_container_width=True)

if not API_KEY:
    st.error("SERPAPI_KEY is not detected in Streamlit Secrets.")
    st.stop()
if not analyse and "title_result" not in st.session_state:
    st.info("Enter up to five titles and press **Analyse titles**.")
    st.stop()

if analyse:
    if not titles: st.error("Enter at least one title."); st.stop()
    with st.spinner("Collecting title search intelligence…"):
        try:
            tdf=timeline(API_KEY,titles,region,duration)
            related_map={t:flatten_related(related(API_KEY,t,region,duration)) for t in titles}
            region_rows=regions(API_KEY,titles,region,duration)
            suggestions={t:autocomplete(API_KEY,t)[:5] for t in titles}
            st.session_state["title_result"]={"titles":titles,"platforms":platforms,"timeline":tdf,
                "related":related_map,"regions":region_rows,"suggestions":suggestions,
                "region":region,"duration":duration}
        except Exception as e:
            st.error(f"Analysis failed: {e}"); st.stop()

R=st.session_state["title_result"]
titles=R["titles"]; tdf=R["timeline"]; related_map=R["related"]
platforms=R["platforms"]+[""]*5
platform_map={t:platforms[i] if i<len(platforms) else "" for i,t in enumerate(titles)}
mets={t:metrics(tdf,t) for t in titles}
scores={t:momentum(mets[t],related_map[t]) for t in titles}

st.subheader("Audience Interest Comparison")
cols=st.columns(min(4,len(titles)+1))
leader=max(titles,key=lambda t:mets[t]["avg"])
fast=max(titles,key=lambda t:mets[t]["growth"] if mets[t]["growth"] is not None else -999)
mom=max(titles,key=lambda t:scores[t])
cols[0].metric("Interest leader",leader,f'{mets[leader]["avg"]:.1f} avg interest')
if len(cols)>1: cols[1].metric("Fastest growing",fast,f'{mets[fast]["growth"]:+.1f}%' if mets[fast]["growth"] is not None else "n/a")
if len(cols)>2: cols[2].metric("Momentum leader",mom,f'{scores[mom]}/100')
if len(cols)>3: cols[3].metric("Titles compared",len(titles))

if not tdf.empty:
    cdf=tdf.copy(); cdf["date"]=pd.to_datetime(cdf["date"],errors="coerce")
    cdf=cdf.dropna(subset=["date"]).sort_values("date")
    long=cdf.melt(id_vars="date",value_vars=[t for t in titles if t in cdf],var_name="Title",value_name="Interest")
    fig=px.line(long,x="date",y="Interest",color="Title")
    fig.update_traces(line_width=2.5)
    fig.update_layout(height=450,hovermode="x unified",xaxis_title="",yaxis_title="Google Trends interest (0–100)",legend_title="")
    fig.update_xaxes(nticks=8,tickformat="%d %b" if R["duration"]!="Past 24 hours" else "%I %p")
    fig.update_yaxes(range=[0,105])
    st.plotly_chart(fig,use_container_width=True)

summary=pd.DataFrame([{"Title":t,"Competitor / platform":platform_map[t] or "Not set",
    "Average interest":round(mets[t]["avg"],1),"Peak":round(mets[t]["peak"],1),
    "Growth %":round(mets[t]["growth"],1) if mets[t]["growth"] is not None else None,
    "Momentum / 100":scores[t]} for t in titles])
st.dataframe(summary,use_container_width=True,hide_index=True)
st.caption("Google Trends interest is relative 0–100. Momentum is an internal transparent score: 40% recent growth, 25% rising-query strength, 20% peak interest and 15% consistency.")

st.subheader("Title Intelligence")
tabs=st.tabs(titles)
for tab,t in zip(tabs,titles):
    with tab:
        st.markdown(f"### {t}  ·  {platform_map[t] or 'Platform not set'}")
        rows=related_map[t]
        a,b=st.columns([1.45,1])
        with a:
            st.write("**Related and rising queries**")
            if rows:
                rdf=pd.DataFrame(rows)
                st.dataframe(rdf,use_container_width=True,hide_index=True,
                    column_config={"query":"Query","bucket":"Trend type","value":"Trend value","intent":"Inferred intent"})
            else: st.caption("No related-query rows returned.")
        with b:
            st.write("**Audience curiosity stage**")
            ish=intent_share(rows)
            if not ish.empty:
                ifig=px.bar(ish,x="Query-intent share %",y="Intent",orientation="h")
                ifig.update_layout(height=330,xaxis_title="Query-intent share %",yaxis_title="")
                st.plotly_chart(ifig,use_container_width=True)
                primary=ish.iloc[0]["Intent"]
                st.info(f"Primary inferred search state: **{primary}**")
            else: st.caption("Not enough query data to infer intent.")
        sugg=R["suggestions"].get(t,[])
        if sugg:
            with st.expander("Title / topic resolution suggestions"):
                st.json(sugg)

st.subheader("Keyword Opportunity Gap")
gaps=keyword_gap(related_map)
if gaps:
    gapdf=pd.DataFrame(gaps)
    target=st.selectbox("Find competitor keyword gaps for",titles)
    st.dataframe(gapdf[gapdf["Target"]==target].drop(columns=["Target"]),use_container_width=True,hide_index=True)
    st.info("These are rising queries seen around compared titles but absent from the selected title's collected related-query set. Treat them as content/research opportunities, not guaranteed SEO wins.")
else:
    st.caption("No clear cross-title query gaps were found.")

st.subheader("Regional Demand")
rr=R["regions"]
if rr:
    regdf=pd.DataFrame(rr)
    st.dataframe(regdf,use_container_width=True,hide_index=True)
    st.caption("Regional fields are shown as returned by Google Trends. Relative values are not exact search volumes.")
else:
    st.caption("No regional breakdown was returned for this comparison.")

st.subheader("What changed?")
for t in titles:
    rows=related_map[t]
    rising=[r for r in rows if r["bucket"]=="Rising"]
    intents=pd.Series([r["intent"] for r in rising]).value_counts() if rising else pd.Series(dtype=int)
    growth=mets[t]["growth"]
    direction="increased" if growth is not None and growth>10 else ("declined" if growth is not None and growth<-10 else "was broadly stable")
    theme=intents.index[0] if len(intents) else "no dominant rising-query intent"
    st.markdown(f"**{t}:** Search interest {direction} in the selected timeline; the strongest inferred intent among rising queries is **{theme}**.")

st.caption("Title Search Intelligence V1 · On-demand SerpApi / Google Trends analysis · Intent and momentum outputs are analytical models, not Google-provided metrics.")
