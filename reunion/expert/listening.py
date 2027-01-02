"""Turn a continuous audio stream into phrases and phrases into text."""
import io, json, math, uuid, wave
from difflib import SequenceMatcher
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import numpy as np
from proveedores import Fallo

RATE=16000
BLOCK=RATE//20  # 50 ms

def to_mono16k(raw,channels,rate):
    """Native device audio (int16) to 16 kHz mono."""
    x=np.frombuffer(raw,np.int16).astype(np.float32)
    x=x[:len(x)//channels*channels].reshape(-1,channels).mean(axis=1)
    if rate==RATE or not len(x): return x.astype(np.int16)
    width=max(1,round(rate/RATE))
    if width>1:
        padded=np.pad(x,(width//2,width-1-width//2),mode="edge")
        x=np.convolve(padded,np.ones(width,np.float32)/width,"valid")
    n=round(len(x)*RATE/rate)
    return np.interp(np.arange(n)*rate/RATE,np.arange(len(x)),x).astype(np.int16)

class Phrases:
    """Cut speech at pauses. Yields int16 arrays."""
    def __init__(self,pause=0.7,minimum=0.35,maximum=18.0,floor=120.0):
        self.pause,self.minimum,self.maximum=int(pause*20),int(minimum*20),int(maximum*20)
        self.lowest=floor; self.noise=floor
        self.rest=np.zeros(0,np.int16); self.before=[]; self.blocks=[]
        self.voiced=self.quiet=0; self.level=0.0
    def feed(self,samples):
        self.rest=np.concatenate([self.rest,samples])
        out=[]
        while len(self.rest)>=BLOCK:
            block,self.rest=self.rest[:BLOCK],self.rest[BLOCK:]
            phrase=self._block(block)
            if phrase is not None: out.append(phrase)
        return out
    def _block(self,block):
        self.level=level=float(np.sqrt(np.mean(block.astype(np.float32)**2)))
        speech=level>max(self.lowest*1.5,self.noise*2.5)
        # Follow the room: down quickly, up slowly, so speech does not become "noise".
        self.noise=max(self.lowest*.3,self.noise+(level-self.noise)*(.2 if level<self.noise else .003))
        if not self.blocks:
            if not speech:
                self.before=(self.before+[block])[-6:]
                return None
            self.blocks=self.before; self.before=[]
        self.blocks.append(block)
        if speech: self.voiced+=1; self.quiet=0
        else: self.quiet+=1
        if self.quiet>=self.pause or len(self.blocks)>=self.maximum: return self.flush()
        return None
    def flush(self):
        phrase=np.concatenate(self.blocks) if self.voiced>=self.minimum else None
        self.blocks=[]; self.voiced=self.quiet=0
        return phrase

class ServiceError(Exception):
    """User-facing problem; `fatal` means retrying cannot help."""
    def __init__(self,message,fatal=False):
        super().__init__(message); self.fatal=fatal

def explain(error):
    if isinstance(error,ServiceError): return error
    if isinstance(error,Fallo): return ServiceError(str(error),error.tipo in ("clave","cuota","acceso"))
    if isinstance(error,HTTPError):
        try: detail=json.loads(error.read().decode("utf-8","replace")).get("error") or {}
        except Exception: detail={}
        code=detail.get("code") or detail.get("type") or ""
        if error.code==401: return ServiceError("La clave de OpenAI no es válida.",True)
        if code=="insufficient_quota": return ServiceError("La cuenta de OpenAI no tiene saldo.",True)
        if error.code in (403,404): return ServiceError("Tu cuenta de OpenAI no tiene acceso a este modelo.",True)
        return ServiceError("OpenAI no respondió bien (código %d)."%error.code)
    if isinstance(error,OSError): return ServiceError("Sin conexión con OpenAI.")
    return ServiceError("La respuesta del proveedor no se pudo leer.")

def wav(samples):
    f=io.BytesIO()
    with wave.open(f,"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(samples.tobytes())
    return f.getvalue()

class Transcriber:
    URL="https://api.openai.com/v1/audio/transcriptions"
    def __init__(self,key,model="gpt-transcribe",languages=("es","en"),opener=urlopen):
        self.key,self.model,self.languages,self.opener=key,model,languages,opener
    def __call__(self,samples):
        edge=uuid.uuid4().hex
        fields=[("model",self.model),("response_format","json")]+[("languages[]",l) for l in self.languages]
        body=b"".join(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n'%(edge,k,v)).encode() for k,v in fields)
        body+=('--%s\r\nContent-Disposition: form-data; name="file"; filename="audio.wav"\r\nContent-Type: audio/wav\r\n\r\n'%edge).encode()
        body+=wav(samples)+("\r\n--%s--\r\n"%edge).encode()
        with self.opener(Request(self.URL,data=body,headers={"Authorization":"Bearer "+self.key,"Content-Type":"multipart/form-data; boundary="+edge}),timeout=30) as r:
            return (json.load(r).get("text") or "").strip()

def same_speech(a,b):
    """The microphone also picks up the loudspeaker: detect the repeated phrase."""
    a,b=(" ".join("".join(c for c in t.casefold() if c.isalnum() or c.isspace()).split()) for t in (a,b))
    if min(len(a),len(b))<8: return a==b
    if a in b or b in a: return True
    return SequenceMatcher(None,a,b).ratio()>.72
