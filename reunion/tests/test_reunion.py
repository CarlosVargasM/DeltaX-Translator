import asyncio, base64, json, sys, threading, time, types
from pathlib import Path
import numpy as np
import pytest
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
sys.path.insert(0, str(Path(__file__).parents[1]))
import dispositivos
from interprete import A16k, Canal, ErrorDefinitivo, Google, OpenAI
from mezcla import RATE, Mezcla, nivel
from reunion import Reunion

VOZ = (np.sin(np.arange(2400) / 10) * 8000).astype(np.int16)
CALLA = np.zeros(2400, np.int16)


class Servidor:
    """Imita a ambos servicios. Cada bloque recibido vuelve como 'traducción'."""
    def __init__(self, motor, cae=(), rechaza=None, frase_final=b"\x01\x00" * 100):
        self.motor, self.cae, self.rechaza, self.final = motor, set(cae), rechaza, frase_final
        self.sesiones, self.recibido, self.inicios, self.cabeceras = 0, 0, [], []

    async def __call__(self, ws):
        self.sesiones += 1
        numero, bloques = self.sesiones, 0
        self.cabeceras.append(ws.request.headers)
        async for crudo in ws:
            m = json.loads(crudo)
            if self.motor is OpenAI:
                if m["type"] == "session.update":
                    self.inicios.append(m)
                    if self.rechaza:
                        await ws.send(json.dumps({"type": "error", "error": {"code": self.rechaza}})); continue
                    await ws.send('{"type":"session.updated"}')
                elif m["type"] == "session.close":
                    await asyncio.sleep(.1)
                    await self.voz(ws, self.final); await ws.send('{"type":"session.closed"}'); return
                else:
                    bloques += 1; self.recibido += 1; await self.voz(ws, base64.b64decode(m["audio"]))
            elif "setup" in m:
                self.inicios.append(m)
                if self.rechaza and self.rechaza(m):
                    await ws.close(1007, "Unknown name"); return
                await ws.send(b'{"setupComplete":{}}')
            elif m["realtimeInput"].get("audioStreamEnd"):
                await asyncio.sleep(.1); await self.voz(ws, self.final)
            else:
                assert m["realtimeInput"]["audio"]["mimeType"] == "audio/pcm;rate=16000"
                bloques += 1; self.recibido += 1; await self.voz(ws, base64.b64decode(m["realtimeInput"]["audio"]["data"]))
            if numero in self.cae and bloques == 3:
                ws.transport.abort(); return

    async def voz(self, ws, pcm):
        d = base64.b64encode(pcm).decode()
        if self.motor is OpenAI:
            await ws.send(json.dumps({"type": "session.output_audio.delta", "delta": d}))
        else:
            await ws.send(json.dumps({"serverContent": {"modelTurn": {"parts": [{"inlineData": {"data": d}}]},
                                                        "outputTranscription": {"text": "hola"}}}))


async def correr(motor, servidor, sesiones=1, ajustar=lambda m: None, bloques=30):
    audio, estados = [], []
    async with serve(servidor, "127.0.0.1", 0) as s:
        puerto = s.sockets[0].getsockname()[1]
        def conectar(url, **k):
            assert "clave" not in url
            return connect(f"ws://127.0.0.1:{puerto}", **k)
        m = motor("es", "clave"); ajustar(m)
        if m.callado: m.callado = .3
        c = Canal(m, conectar, audio.append, lambda t: None, estados.append, espera=.02)
        t = asyncio.create_task(c.ejecutar())
        i = despues = servidor.enviados = 0
        limite = time.monotonic() + 40  # abrir una conexión puede tardar en Windows
        while despues < bloques and not t.done() and time.monotonic() < limite:
            c.enviar((VOZ if i % 10 < 3 else CALLA).tobytes()); await asyncio.sleep(.03)
            i += 1
            despues += estados.count("activo") >= sesiones
        servidor.enviados = i
        await asyncio.sleep(.1); c.detener(); await asyncio.wait_for(t, 10)
    return audio, estados

@pytest.mark.parametrize("motor", [OpenAI, Google])
def test_entrega_ultima_frase(motor):
    s = Servidor(motor)
    audio, _ = asyncio.run(correr(motor, s))
    assert s.recibido == s.enviados and audio[-1] == s.final and s.sesiones == 1

@pytest.mark.parametrize("motor", [OpenAI, Google])
def test_reconecta(motor):
    s = Servidor(motor, cae={1, 2})
    _, estados = asyncio.run(correr(motor, s, 3))
    assert s.sesiones == 3 and "reconectando" in estados and estados[-1] == "activo" and s.recibido >= 30

@pytest.mark.parametrize("motor", [OpenAI, Google])
def test_renueva_sin_perder_audio(motor):
    def corto(m): m.renovar, m.limite = .5, 1
    s = Servidor(motor)
    audio, estados = asyncio.run(correr(motor, s, 3, corto))
    assert s.sesiones >= 3 and s.recibido == s.enviados and "reconectando" not in estados
    assert audio.count(s.final) == s.sesiones and len(audio) == s.enviados + s.sesiones

@pytest.mark.parametrize("codigo", ["invalid_api_key", "insufficient_quota"])
def test_error_definitivo(codigo):
    with pytest.raises(ErrorDefinitivo):
        asyncio.run(correr(OpenAI, Servidor(OpenAI, rechaza=codigo)))

def test_google_prueba_otra_configuracion():
    s = Servidor(Google, rechaza=lambda m: "outputAudioTranscription" in m["setup"]["generationConfig"])
    audio, estados = asyncio.run(correr(Google, s))
    assert audio and "outputAudioTranscription" in s.inicios[-1]["setup"] and "reconectando" not in estados
    assert s.cabeceras[0]["x-goog-api-key"] == "clave"

def test_a16k():
    r = A16k()
    onda = (np.sin(2 * np.pi * 1000 * np.arange(24000) / RATE) * 10000).astype(np.int16)
    sal = np.concatenate([np.frombuffer(r(onda[i:i + 2400].tobytes()), np.int16) for i in range(0, 24000, 2400)])
    assert len(sal) == 16000
    f = np.abs(np.fft.rfft(sal[1000:9000] * np.hanning(8000)))
    assert abs(f.argmax() * 2 - 1000) <= 4 and 6500 < nivel(sal[1000:]) < 7600
    alto = (np.sin(2 * np.pi * 11000 * np.arange(24000) / RATE) * 10000).astype(np.int16)
    assert nivel(np.frombuffer(A16k()(alto.tobytes()), np.int16)[200:]) < 200

def test_original_baja_solo_si_hay_traduccion():
    m = Mezcla()
    def pasa(n, trad=False):
        out = []
        for _ in range(n):
            m.poner_original(VOZ)
            if trad: m.poner_traduccion(CALLA + 1000)
            out.append(np.concatenate([m.sacar(480) for _ in range(5)]))
        return np.concatenate(out[len(out) // 2:])
    assert nivel(pasa(20)) > 5000               # español: pasa entero
    con = pasa(20, True)
    assert m.traduciendo and nivel(con - 1000) < 1200
    assert nivel(pasa(80)) > 5000 and not m.traduciendo   # vuelve al hablar español
    m.poner_traduccion(VOZ, "ingles", decide=False); assert not m.traduciendo

def test_cables():
    d = lambda i, n, e, s: dict(id=i, nombre=n, entrada=e, salida=s)
    l = [d(0, "Micrófono (Realtek)", 2, 0), d(1, "Audífonos", 0, 2), d(2, "CABLE Input (VB-Audio Virtual Cable)", 0, 2),
         d(3, "CABLE Output (VB-Audio Virtual Cable)", 2, 0), d(4, "Hi-Fi Cable Input (VB-Audio Hi-Fi Cable)", 0, 2),
         d(5, "Hi-Fi Cable Output (VB-Audio Hi-Fi Cable)", 2, 0)]
    assert [(c["input"]["id"], c["output"]["id"]) for c in dispositivos.cables(l)] == [(2, 3), (4, 5)]
    assert [x["id"] for x in dispositivos.ordenar(l, 3, "entrada")] == [0]
    assert len(dispositivos.cables(l[:4])) == 1

@pytest.mark.parametrize("motor", [OpenAI, Google])
def test_reunion_completa(motor):
    """Audio simulado: 2 = hacia Meet, 1 = audífonos, 0 = micrófono, 5 = Meet."""
    oido = {1: [], 2: []}
    class Error(Exception): pass
    class Flujo:
        def __init__(self, device, blocksize, callback, **k):
            self.d, self.n, self.f, self.active = device, blocksize, callback, False
        def start(self):
            self.active = True; self.h = threading.Thread(target=self.va, daemon=True); self.h.start()
        def stop(self): self.active = False
        close = stop
        def va(self):
            while self.active:
                b = np.zeros((self.n, 1), np.int16)
                if self.d in oido: self.f(b, self.n, None, None); oido[self.d].append(b.copy())
                else: b[:, 0] = VOZ if self.d == 5 else CALLA; self.f(b, self.n, None, None)
                time.sleep(self.n / RATE)
    class Entrada(Flujo): pass
    sd = types.SimpleNamespace(InputStream=Entrada, OutputStream=type("Salida", (Flujo,), {}), PortAudioError=Error)
    s, fin, listo = Servidor(motor), [], threading.Event()
    async def servidor():
        async with serve(s, "127.0.0.1", 0) as x:
            s.puerto = x.sockets[0].getsockname()[1]; listo.set(); await asyncio.sleep(60)
    threading.Thread(target=lambda: asyncio.run(servidor()), daemon=True).start(); listo.wait()
    hecho = threading.Event()
    r = Reunion(sd, lambda u, **k: connect(f"ws://127.0.0.1:{s.puerto}", **k), motor.nombre, "k", 0, 1, 2, 5,
                lambda *a: None, lambda e: None, lambda m: (fin.append(m), hecho.set()))
    r.iniciar()
    def hasta(n):
        limite = time.monotonic() + 15
        while len([e for e in r.estados.values() if e == "activo"]) < n and time.monotonic() < limite: time.sleep(.05)
        time.sleep(1.5)
    hasta(2)
    solo_yo = nivel(np.concatenate(oido[2])[:, 0]); assert solo_yo < 5 and nivel(np.concatenate(oido[1])[:, 0]) > 1000
    r.para_todos = True; hasta(3); assert s.sesiones == 3
    assert nivel(np.concatenate(oido[2])[-RATE // 480:, 0]) > 1000
    r.para_todos = False; time.sleep(.6); assert s.sesiones == 3
    r.detener(); assert hecho.wait(8) and fin == [""]
