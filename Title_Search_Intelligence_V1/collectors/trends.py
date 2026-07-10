import pandas as pd
from collectors.serpapi_client import SerpApiClient

GEO={"India":"IN","Tamil Nadu":"IN-TN","Worldwide":"","United States":"US",
     "United Kingdom":"GB","UAE":"AE","Singapore":"SG"}
DATE={"Past 24 hours":"now 1-d","Past 7 days":"now 7-d","Past 30 days":"today 1-m",
      "Past 90 days":"today 3-m","Past 12 months":"today 12-m"}

def timeline(api_key,titles,region,duration):
    d=SerpApiClient(api_key).get(engine="google_trends",q=",".join(titles),
        data_type="TIMESERIES",geo=GEO.get(region,"IN"),date=DATE.get(duration,"now 7-d"))
    rows=[]
    for p in d.get("interest_over_time",{}).get("timeline_data",[]):
        row={"date":p.get("date","")}
        for v in p.get("values",[]):
            row[v.get("query","")]=v.get("value")
        rows.append(row)
    return pd.DataFrame(rows)

def related(api_key,title,region,duration):
    d=SerpApiClient(api_key).get(engine="google_trends",q=title,
        data_type="RELATED_QUERIES",geo=GEO.get(region,"IN"),date=DATE.get(duration,"now 7-d"))
    return d.get("related_queries",{})

def regions(api_key,titles,region,duration):
    d=SerpApiClient(api_key).get(engine="google_trends",q=",".join(titles),
        data_type="GEO_MAP",geo=GEO.get(region,"IN"),date=DATE.get(duration,"now 7-d"))
    return d.get("interest_by_region",[])

def autocomplete(api_key,title):
    try:
        d=SerpApiClient(api_key).get(engine="google_trends_autocomplete",q=title,hl="en")
        return d.get("suggestions",[])
    except Exception:
        return []
