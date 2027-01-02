"""Semantic retrieval with injectable embeddings and existing HTTP transport."""
import math
from .research import request

class Embeddings:
    def __init__(self,key,transport=request,model="text-embedding-3-small"):
        self.key,self.transport,self.model=key,transport,model
    def __call__(self,text):
        result=self.transport("https://api.openai.com/v1/embeddings",self.key,{"model":self.model,"input":text})
        return result["data"][0]["embedding"]

def unit(vector):
    v=tuple(float(x) for x in vector)
    norm=math.sqrt(sum(x*x for x in v))
    if not v or not math.isfinite(norm) or norm==0: raise ValueError("Invalid embedding")
    return tuple(x/norm for x in v)

class SemanticIndex:
    def __init__(self,embed):
        self.embed=embed
        self.items=[]
    def add(self,chunk):
        v=unit(self.embed(chunk["text"]))
        if self.items and len(v)!=len(self.items[0][1]): raise ValueError("Embedding dimension mismatch")
        self.items.append((dict(chunk),v))
    def search(self,query,limit=5):
        if not query.strip() or not self.items: return []
        q=unit(self.embed(query))
        if len(q)!=len(self.items[0][1]): raise ValueError("Embedding dimension mismatch")
        ranked=sorted(((sum(a*b for a,b in zip(q,v)),c) for c,v in self.items),key=lambda x:x[0],reverse=True)
        return [dict(c,score=s) for s,c in ranked[:max(0,limit)]]
