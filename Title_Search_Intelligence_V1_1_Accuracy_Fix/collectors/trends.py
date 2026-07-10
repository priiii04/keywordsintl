import pandas as pd
from collectors.serpapi_client import SerpApiClient

GEO={"India":"IN","Tamil Nadu":"IN-TN","Worldwide":"","United States":"US",
     "United Kingdom":"GB","UAE":"AE","Singapore":"SG"}
DATE={"Past 24 hours":"now 1-d","Past 7 days":"now 7-d","Past 30 days":"today 1-m",
      "Past 90 days":"today 3-m","Past 12 months":"today 12-m"}

def autocomplete(api_key,title):
    try:
        d=SerpApiClient(api_key).get(engine="google_trends_autocomplete",q=title,hl="en")
        return d.get("suggestions",[]) or []
    except Exception:
        return []

def resolve_title(api_key,title):
    suggestions=autocomplete(api_key,title)
    wanted=("film","movie","television","tv","series","show","program")
    best=None
    for s in suggestions:
        label=str(s.get("title") or s.get("name") or "")
        typ=str(s.get("type") or s.get("subtitle") or "")
        text=(label+" "+typ).lower()
        if any(w in text for w in wanted):
            best=s
            break
    if best is None and suggestions:
        first=suggestions[0]
        label=str(first.get("title") or first.get("name") or "")
        if label.lower().strip()==title.lower().strip():
            best=first
    if best:
        token=best.get("mid") or best.get("topic_id") or best.get("id")
        label=best.get("title") or best.get("name") or title
        typ=best.get("type") or best.get("subtitle") or "Google Trends suggestion"
        if token:
            return {"input":title,"query":str(token),"label":str(label),"type":str(typ),
                    "resolved":True,"suggestions":suggestions[:5]}
    return {"input":title,"query":title,"label":title,"type":"Raw search term",
            "resolved":False,"suggestions":suggestions[:5]}

def timeline(api_key,queries,region,duration):
    d=SerpApiClient(api_key).get(engine="google_trends",q=",".join(queries),
        data_type="TIMESERIES",geo=GEO.get(region,"IN"),date=DATE.get(duration,"now 7-d"))
    rows=[]
    for p in d.get("interest_over_time",{}).get("timeline_data",[]):
        row={"date":p.get("date","")}
        for v in p.get("values",[]):
            row[str(v.get("query",""))]=v.get("value")
        rows.append(row)
    return pd.DataFrame(rows)

def related(api_key,query,region,duration):
    d=SerpApiClient(api_key).get(engine="google_trends",q=query,
        data_type="RELATED_QUERIES",geo=GEO.get(region,"IN"),date=DATE.get(duration,"now 7-d"))
    return d.get("related_queries",{})

def regions(api_key,queries,region,duration):
    d=SerpApiClient(api_key).get(engine="google_trends",q=",".join(queries),
        data_type="GEO_MAP",geo=GEO.get(region,"IN"),date=DATE.get(duration,"now 7-d"))
    return d.get("interest_by_region",[])
