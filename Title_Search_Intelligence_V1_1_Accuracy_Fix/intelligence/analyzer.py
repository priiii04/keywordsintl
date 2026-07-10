import pandas as pd

INTENTS={
"Awareness":["trailer","teaser","release","release date","promo","first look"],
"Discovery":["cast","story","plot","movie","series","what is","wiki","wikipedia"],
"Evaluation":["review","rating","imdb","worth watching","reaction"],
"Watch intent":["ott","where to watch","watch online","stream","zee5","netflix","prime video","jiohotstar"],
"Discussion":["ending","explained","killer","climax","who killed","murderer"],
"Music":["song","music","lyrics","bgm","soundtrack"],
}

def intent(query):
    q=str(query).lower()
    scores={k:sum(x in q for x in vals) for k,vals in INTENTS.items()}
    best=max(scores,key=scores.get)
    return best if scores[best] else "Other"

def flatten_related(payload):
    rows=[]
    if not isinstance(payload,dict): return rows
    for bucket in ("rising","top"):
        for x in payload.get(bucket,[]) or []:
            q=x.get("query","")
            raw=x.get("extracted_value",x.get("value"))
            rows.append({"query":q,"bucket":bucket.title(),"value":raw,"intent":intent(q)})
    seen=set(); out=[]
    for r in rows:
        key=r["query"].strip().lower()
        if key and key not in seen:
            seen.add(key); out.append(r)
    return out

def metrics(df,column):
    empty={"avg":0,"peak":0,"growth":None,"consistency":0,"nonzero_share":0,
           "baseline":0,"current":0,"growth_label":"Insufficient data"}
    if df.empty or column not in df: return empty
    s=pd.to_numeric(df[column],errors="coerce").dropna()
    if s.empty: return empty
    half=max(1,len(s)//2)
    prev=float(s.iloc[:half].mean()); cur=float(s.iloc[half:].mean())
    nz=float((s>0).mean()*100)
    if prev < 3:
        growth=None
        growth_label="Low-base surge" if cur>prev and cur>=1 else "Low base"
    else:
        growth=(cur-prev)/prev*100
        growth_label=f"{growth:+.1f}%"
    consistency=max(0,100-float(s.std() if len(s)>1 else 0))
    return {"avg":float(s.mean()),"peak":float(s.max()),"growth":growth,
            "consistency":consistency,"nonzero_share":nz,"baseline":prev,
            "current":cur,"growth_label":growth_label}

def confidence(resolved,metric):
    coverage=metric["nonzero_share"]
    if resolved and coverage>=60: return "High"
    if (resolved and coverage>=25) or coverage>=60: return "Medium"
    return "Low"

def momentum(metric, related_rows):
    if metric["growth"] is None:
        growth_score=min(55, metric["current"]*4)
    else:
        growth=max(-100,min(200,metric["growth"]))
        growth_score=(growth+100)/300*100
    rising=[r for r in related_rows if r["bucket"]=="Rising"]
    rise_score=min(100,len(rising)*10)
    return round(.4*growth_score+.25*rise_score+.2*metric["peak"]+.15*metric["consistency"])

def intent_share(rows):
    if not rows: return pd.DataFrame()
    d=pd.DataFrame(rows); c=d["intent"].value_counts()
    return pd.DataFrame({"Intent":c.index,"Query-intent share %":(c/c.sum()*100).round(1).values})

def keyword_gap(title_rows):
    result=[]
    for target in title_rows:
        own={r["query"].lower() for r in title_rows[target]}
        competitor={}
        for other in title_rows:
            if other==target: continue
            for r in title_rows[other]:
                if r["bucket"]=="Rising" and r["query"].lower() not in own:
                    competitor[r["query"].lower()]=competitor.get(r["query"].lower(),0)+1
        for q,count in sorted(competitor.items(),key=lambda x:x[1],reverse=True)[:15]:
            result.append({"Target":target,"Competitor rising query":q,"Gap":"Absent",
                           "Seen across competitors":count})
    return result
