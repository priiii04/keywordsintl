import requests
BASE="https://serpapi.com/search.json"
class SerpApiClient:
    def __init__(self,key): self.key=key
    def get(self,**params):
        params["api_key"]=self.key
        r=requests.get(BASE,params=params,timeout=45)
        r.raise_for_status()
        d=r.json()
        if d.get("error"): raise RuntimeError(d["error"])
        return d
