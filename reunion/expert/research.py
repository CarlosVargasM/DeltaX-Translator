"""Explicitly authorized read-only connectors and research utilities."""
import json, re, math, shutil
from pathlib import Path
from datetime import date
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote
from dataclasses import dataclass
def request(url, token=None, payload=None):
    headers={"Accept":"application/json","User-Agent":"DeltaX-Expert"}
    if token: headers["Authorization"]="Bearer "+token
    if payload is not None: headers["Content-Type"]="application/json"
    with urlopen(Request(url,headers=headers,data=None if payload is None else json.dumps(payload).encode()),timeout=30) as r:
        return json.load(r)
def _all_pages(url, token, params, key):
    result = {}
    items = []
    seen = set()
    while True:
        page = request(url+"?"+urlencode(params), token)
        items.extend(page.get(key, []))
        result.update(page)
        next_token = page.get("nextPageToken")
        if not next_token:
            result.pop("nextPageToken", None)
            result[key] = items
            return result
        if next_token in seen:
            raise RuntimeError("Repeated pagination token")
        seen.add(next_token)
        params["pageToken"] = next_token
def drive(token, query=""):
    params={"fields":"nextPageToken,files(id,name,mimeType,webViewLink)","pageSize":100}
    if query: params["q"]=query
    return _all_pages("https://www.googleapis.com/drive/v3/files",token,params,"files")
def gmail(token, query=""):
    return _all_pages("https://gmail.googleapis.com/gmail/v1/users/me/messages",token,{"q":query,"maxResults":100},"messages")
def github(token, owner, repo, path=""):
    return request("https://api.github.com/repos/"+quote(owner,safe="")+"/"+quote(repo,safe="")+"/contents/"+quote(path,safe="/"),token)
@dataclass
class Source:
    title:str
    url:str
    text:str
    published:str=""
    official:bool=False
def tokens(s): return set(re.findall(r"\w+",s.lower()))
class Index:
    def __init__(self): self.items=[]
    def add(self,source): self.items.append(source)
    def search(self,query):
        q=tokens(query)
        def score(s):
            t=tokens(s.title+" "+s.text)
            return len(q&t)/math.sqrt(max(1,len(q)*len(t)))
        return sorted((s for s in self.items if score(s)>0),key=score,reverse=True)
def history(path,query):
    data=json.loads(Path(path).read_text(encoding="utf-8"))
    idx=Index()
    for item in data: idx.add(Source(**item))
    return idx.search(query)
def web_search(key,query):
    return request("https://api.openai.com/v1/responses",key,{"model":"gpt-6-luna","tools":[{"type":"web_search"}],"input":query})
def prioritize(sources,official_hosts):
    from urllib.parse import urlparse
    def official(s):
        host=urlparse(s.url).hostname or ""
        return any(host==h or host.endswith("."+h) for h in official_hosts)
    return sorted(sources,key=lambda s:(official(s),s.published),reverse=True)
def stale(source,max_days=365,today=None):
    if not source.published: return None
    return ((today or date.today())-date.fromisoformat(source.published)).days>max_days
def crosscheck(claim,sources):
    from urllib.parse import urlparse
    matches=[s for s in sources if claim.casefold() in s.text.casefold()]
    return {"matches":matches,"distinct_hosts":len({urlparse(s.url).hostname for s in matches})}
def contrast(context,external,query):
    a,b=Index(),Index()
    for s in context:a.add(s)
    for s in external:b.add(s)
    return {"context":a.search(query),"external":b.search(query)}
def referenced_answer(sources):
    return "\n".join(f"{s.text} [{i}]\n[{i}] {s.title}: {s.url}" for i,s in enumerate(sources,1))
def export_copy(source,destination):
    return shutil.copy2(source,destination)
def share_local(source,destination,authorized=False):
    if authorized is not True: raise PermissionError("Autorización explícita requerida")
    return export_copy(source,destination)
