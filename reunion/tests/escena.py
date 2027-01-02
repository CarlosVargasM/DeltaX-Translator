"""Reunión simulada para probar la app real: audio y servicios falsos, pantalla y lógica verdaderas."""
import asyncio, base64, json, sys, threading, time, types
from pathlib import Path
import numpy as np
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
sys.path.insert(0, str(Path(__file__).parents[1]))
RATE = 24000
VOZ = (np.sin(np.arange(2400) / 10) * 5000 * (1 + .6 * np.sin(np.arange(2400) / 380))).astype(np.int16)
CALLA = np.zeros(2400, np.int16)


class Servicio:
    """Imita a OpenAI: tras oír voz responde con la frase que toque, por partes y con audio."""
    def __init__(self, frases, demora=.5):
        self.frases, self.demora, self.n, self.puerto, self.sesiones = frases, demora, {"es": 0, "en": 0}, None, []
        self.proveedores = []
        listo = threading.Event()
        async def correr():
            async with serve(self, "127.0.0.1", 0) as s:
                self.puerto = s.sockets[0].getsockname()[1]; listo.set(); await asyncio.Future()
        threading.Thread(target=lambda: asyncio.run(correr()), daemon=True).start(); listo.wait()
    def conectar(self, url, **k):
        clave = k.get("additional_headers", {})
        if "caida" in clave.get("x-goog-api-key", "") + clave.get("Authorization", ""):
            raise OSError("sin red")
        return connect("ws://127.0.0.1:%d" % self.puerto, **k)
    async def __call__(self, ws):
        if "generativelanguage" in ws.request.path or ws.request.headers.get("x-goog-api-key"):
            return await self.google(ws)
        clave = ws.request.headers.get("Authorization", "")[7:]
        idioma, oyendo, tareas = None, 0, []
        async def responder(i):
            await asyncio.sleep(self.demora)
            for p in self.frases[idioma][i % len(self.frases[idioma])].split(" "):
                await ws.send(json.dumps({"type": "session.output_transcript.delta", "delta": p + " "}))
                await ws.send(json.dumps({"type": "session.output_audio.delta", "delta": base64.b64encode((VOZ // 2).tobytes()).decode()}))
                await asyncio.sleep(.06)
        async for crudo in ws:
            m = json.loads(crudo)
            if m["type"] == "session.update" and clave == "agotada":
                await ws.send('{"type":"error","error":{"code":"insufficient_quota"}}')
            elif m["type"] == "session.update":
                idioma = m["session"]["audio"]["output"]["language"]; self.sesiones.append(idioma); await ws.send('{"type":"session.updated"}')
            elif m["type"] == "session.close":
                await asyncio.gather(*tareas); await ws.send('{"type":"session.closed"}'); return
            else:
                fuerte = np.abs(np.frombuffer(base64.b64decode(m["audio"]), np.int16).astype(int)).mean() > 300
                if fuerte and oyendo <= 0:
                    tareas.append(asyncio.create_task(responder(self.n[idioma]))); self.n[idioma] += 1
                oyendo = 8 if fuerte else oyendo - 1

    async def google(self, ws):
        clave, idioma, oyendo, tareas = ws.request.headers.get("x-goog-api-key"), None, 0, []
        async def responder(i):
            await asyncio.sleep(self.demora)
            for p in self.frases[idioma][i % len(self.frases[idioma])].split(" "):
                await ws.send(json.dumps({"serverContent": {"outputTranscription": {"text": p + " "}, "modelTurn": {"parts": [
                    {"inlineData": {"data": base64.b64encode((VOZ // 2).tobytes()).decode()}}]}}}))
                await asyncio.sleep(.06)
        async for crudo in ws:
            m = json.loads(crudo)
            if "setup" in m:
                if clave == "agotada":
                    return await ws.close(1011, "You exceeded your current quota")
                idioma = m["setup"]["generationConfig"]["translationConfig"]["targetLanguageCode"]
                self.sesiones.append(idioma); self.proveedores.append("Google"); await ws.send('{"setupComplete":{}}')
            elif m["realtimeInput"].get("audioStreamEnd"):
                await asyncio.gather(*tareas); return
            else:
                fuerte = np.abs(np.frombuffer(base64.b64decode(m["realtimeInput"]["audio"]["data"]), np.int16).astype(int)).mean() > 300
                if fuerte and oyendo <= 0:
                    tareas.append(asyncio.create_task(responder(self.n[idioma]))); self.n[idioma] += 1
                oyendo = 8 if fuerte else oyendo - 1


class Audio:
    """Equipos falsos. Enciende `habla[id]` para que ese micrófono tenga voz; `sale[id]` guarda lo reproducido."""
    class PortAudioError(Exception): pass
    NOMBRES = [("Micrófono (Realtek Audio)", 2, 0), ("Audífonos (Realtek Audio)", 0, 2), ("CABLE Input (VB-Audio Virtual Cable)", 0, 2),
               ("CABLE Output (VB-Audio Virtual Cable)", 2, 0), ("Hi-Fi Cable Input (VB-Audio Hi-Fi Cable)", 0, 2), ("Hi-Fi Cable Output (VB-Audio Hi-Fi Cable)", 2, 0)]
    def __init__(self, cables=True):
        self.n = self.NOMBRES if cables else self.NOMBRES[:2]
        self.habla, self.sale = {0: False, 5: False}, {1: [], 2: []}
        yo = self
        class Flujo:
            def __init__(s, device, blocksize, callback, **k): s.d, s.n, s.f, s.active = device, blocksize, callback, False
            def start(s): s.active = True; threading.Thread(target=s.va, daemon=True).start()
            def stop(s): s.active = False
            close = stop
            def va(s):
                sig = time.monotonic()
                while s.active:
                    b = np.zeros((s.n, 1), np.int16)
                    if s.d in yo.sale: s.f(b, s.n, None, None); yo.sale[s.d].append(b.copy())
                    else: b[:, 0] = VOZ if yo.habla[s.d] else CALLA; s.f(b, s.n, None, None)
                    sig += s.n / RATE; time.sleep(max(0, sig - time.monotonic()))
        self.InputStream, self.OutputStream = type("Entrada", (Flujo,), {}), type("Salida", (Flujo,), {})
    def _terminate(self): pass
    _initialize = _terminate
    def play(self, m, *a, **k): self.sale[1].append(m.reshape(-1, 1))
    def query_hostapis(self): return [dict(name="Windows WASAPI", default_input_device=0, default_output_device=1)]
    def query_devices(self): return [dict(name=n, max_input_channels=i, max_output_channels=o, hostapi=0) for n, i, o in self.n]


class Llaves:
    def __init__(self, **k): self.k = k
    def get_password(self, s, m): return self.k.get(m)
    def set_password(self, s, m, v): self.k[m] = v
    def delete_password(self, s, m): del self.k[m]


FRASES = {"es": ["Buenos días. Gracias por acompañarnos hoy desde Santiago.",
                 "¿Cómo planean escalar su solución a otros países de la región?",
                 "Perfecto. Hablemos entonces de los próximos pasos y del calendario."],
          "en": ["Good morning. Thank you for having me. We are ready to share our progress."]}
OIDO = ["Good morning. Thank you for joining us today from Santiago.", "How do you plan to scale your solution internationally?",
        "Great. Let's talk about next steps and the timeline."]
CARTA = {"question_original": OIDO[1], "question": "¿Cómo planean escalar su solución internacionalmente?", "to_user": True,
         "answer_es": "Vamos país por país, con socios locales. Empezamos en Panamá y usamos lo aprendido para entrar a nuevos mercados.",
         "answer_en": "We grow one country at a time, with local partners. We start in Panama, and we use what we learn to enter new markets.",
         "citations": [], "basis": "conversation", "missing": "fechas de entrada a cada país"}


def experto(avisar, demora=.6):
    from expert.live import LiveMeeting
    n = [0]
    def oir(m): n[0] += 1; time.sleep(.2); return OIDO[(n[0] - 1) % 3]
    def pensar(p, d):
        time.sleep(demora)
        if "new_turns" in d:
            return json.dumps({"questions": [CARTA] if any("scale" in t["text"] for t in d["new_turns"]) and not d["already_answered"] else []})
        if "text" in d: return json.dumps({"answer_en": "We can send you the full proposal on Friday."})
        if "instruction" in d: return json.dumps({"answer_es": "Vamos país por país, con socios locales.", "answer_en": "One country at a time, with local partners."})
        return json.dumps({"summary": "Se habló del crecimiento internacional.", "agreements": ["Revisar calendario"], "tasks": [], "open_questions": []})
    return LiveMeeting(pensar, oir, avisar)


def respuestas(visto):
    """Servicios HTTP falsos. La clave decide el caso: mala, agotada, caida o válida."""
    import io
    from urllib.error import HTTPError, URLError
    def abrir(pedido, timeout=None):
        url, cab = pedido.full_url, {k.lower(): v for k, v in pedido.header_items()}
        google = "generativelanguage" in url
        clave = cab.get("x-goog-api-key") if google else cab.get("authorization", "")[7:]
        visto.append(("Google" if google else "OpenAI", url.split("?")[0].split("/")[-1], clave))
        def error(codigo, cuerpo): raise HTTPError(url, codigo, "x", {}, io.BytesIO(json.dumps(cuerpo).encode()))
        if clave == "mala":
            error(400 if google else 401, {"error": {"message": "API key not valid. Please pass a valid API key." if google else "x", "code": "invalid_api_key"}})
        if clave == "caida": raise URLError("sin red")
        if url.split("?")[0].endswith("/models"):   # listar no gasta cuota: una cuenta agotada también responde
            datos = {"models": [{"name": "models/gemini-9-flash", "supportedGenerationMethods": ["generateContent"]},
                                {"name": "models/gemini-embedding-001", "supportedGenerationMethods": ["embedContent"]}]}
        elif clave == "agotada":
            error(429, {"error": {"status": "RESOURCE_EXHAUSTED", "code": "insufficient_quota"}})
        elif url.endswith("/transcriptions") or (url.endswith(":generateContent") and b"inlineData" in pedido.data):
            n = sum(1 for v in visto if v[1] in ("transcriptions", "gemini-9-flash:generateContent") and v[0] == ("Google" if google else "OpenAI"))
            oido = OIDO[1] if n else OIDO[0]
            datos = {"candidates": [{"content": {"parts": [{"text": oido}]}}]} if google else {"text": oido}
        elif url.endswith(":generateContent") or url.endswith("/responses"):
            cuerpo = json.loads(pedido.data)
            prompt = cuerpo["systemInstruction"]["parts"][0]["text"] if google else cuerpo["instructions"]
            entrada = json.loads(cuerpo["contents"][0]["parts"][0]["text"] if google else cuerpo["input"])
            if "new_turns" in entrada and "detecta" in prompt:
                texto = json.dumps({"questions": [CARTA] if not entrada["already_answered"] else []})
            elif "text" in entrada: texto = json.dumps({"answer_en": "We can send you the full proposal on Friday."})
            else: texto = json.dumps({"summary": "Resumen.", "agreements": [], "tasks": [], "open_questions": [], "points": ["p"]})
            datos = ({"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": texto}]}}]} if google else
                     {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": texto}]}]})
        elif url.endswith(":batchEmbedContents"):
            datos = {"embeddings": [{"values": [1.0, 0.0]} for _ in json.loads(pedido.data)["requests"]]}
        elif url.endswith("/embeddings"):
            datos = {"data": [{"index": i, "embedding": [0.0, 1.0, 0.0]} for i, _ in enumerate(json.loads(pedido.data)["input"])]}
        return io.BytesIO(json.dumps(datos).encode())
    return abrir
