import os, sys, tempfile, time
from pathlib import Path
import numpy as np
import pytest
sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
if not os.environ.get("DISPLAY") and sys.platform != "win32": os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtCore import QObject, QSettings
import deltax, escena
import geometria as geo
from mezcla import nivel

Z = (0, 0, 1600, 900)

def test_ventana_no_tapa_los_botones_de_la_reunion():
    for clase, (an, al) in geo.TAMANOS.items():
        x, y = geo.libre(600, 880, an, al, Z)
        assert y + al <= 900 - geo.BARRA
    assert geo.libre(1580, 880, 500, 196, Z) == (1100, 704) or geo.libre(1580, 880, 500, 196, Z)[1] + 196 <= 804
    assert geo.acoplar(1090, 12, 500, 196, Z) == (1100, 0)
    assert geo.acoplar(700, 300, 500, 196, Z) == (700, 300)
    x, y = geo.redimensionar(1100, 0, 500, 196, 420, 640, Z); assert (x, y) == (1180, 0)
    x, y = geo.redimensionar(1520, 700, 80, 80, 500, 196, Z); assert x == 1100

@pytest.fixture(scope="module")
def app(): return deltax.aplicacion()

@pytest.fixture
def crear(app, tmp_path):
    vivos = []
    def f(cables=True, claves=None, lectura=None, **k):
        a, s = escena.Audio(cables), escena.Servicio(escena.FRASES)
        p = deltax.Puente(a, s.conectar, escena.Llaves(**(claves or {"Google": "g", "OpenAI": "o"})), lectura,
                          QSettings(str(tmp_path / "a.ini"), QSettings.IniFormat), escena.experto, lambda t: np.tile(escena.VOZ, 6),
                          abrir=escena.respuestas([]), **k)
        p.motor = "OpenAI"; m = deltax.montar(p); p.colocar(); p.buscarEquipos(); p.ventana.show(); vivos.append((p, m))
        p.audio, p.serv = a, s
        return p
    yield f
    for p, _ in vivos:
        if p.sesion: p.sesion.detener()
        p.pulso.stop()

def hasta(app, cond, s=8):
    fin = time.time() + s
    while time.time() < fin:
        app.processEvents(); time.sleep(.005)
        if cond(): return True
    return False

def dice(app, p, quien, seg=1.2):
    hasta(app, lambda: False, 1.2)
    p.audio.habla[quien] = True; hasta(app, lambda: False, seg); p.audio.habla[quien] = False

def salida(p, desde=0): return nivel(np.concatenate(p.audio.sale[2][desde:])[:, 0])

def test_reunion_de_principio_a_fin(app, crear, tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    p = crear(); assert p.sonidoListo and p.fase == "lista"
    p.iniciar(); assert hasta(app, lambda: p.estado == "Inglés a español")
    dice(app, p, 5); assert hasta(app, lambda: "Santiago." in p.frase)
    assert salida(p) < 5                                             # nada sale sin permiso
    dice(app, p, 5); assert hasta(app, lambda: p.tarjetas == 1)      # pregunta detectada
    assert p.nuevas == 1 and p.tarjeta["original"].startswith("How do you plan"); assert salida(p) < 5
    p.cambiarModo("experto"); assert p.nuevas == 0
    fila = p.lineas.filas[1]; assert fila["original"].startswith("How do you")
    p.rehacer("corta"); assert hasta(app, lambda: p.tarjeta["en"].startswith("One country"))
    p.oirTarjeta(False); hasta(app, lambda: False, .8); assert salida(p) < 5   # escuchar es privado
    n = len(p.audio.sale[2]); p.decirTarjeta(); hasta(app, lambda: False, .8); assert salida(p, n) > 1000
    # tu voz: se traduce, espera y sale solo al autorizar
    hasta(app, lambda: p.sesion.a_meet.pendiente() == 0); hasta(app, lambda: False, .3)
    p.hablar(True); n = len(p.audio.sale[2]); dice(app, p, 0); p.hablar(False)
    assert hasta(app, lambda: "progress." in p.porEnviar); assert salida(p, n) < 5
    p.enviarRevision(); hasta(app, lambda: False, .8); assert salida(p, n) > 500 and p.porEnviar == ""
    hasta(app, lambda: p.sesion.a_meet.pendiente() == 0); hasta(app, lambda: False, .3)
    # descartar: nunca sale
    p.hablar(True); n = len(p.audio.sale[2]); dice(app, p, 0); p.hablar(False); hasta(app, lambda: p.porEnviar != "")
    p.descartarRevision(); hasta(app, lambda: False, 1.5); assert salida(p, n) < 5 and p.porEnviar == ""
    # escribir
    p.escribir("Enviamos la propuesta el viernes"); assert hasta(app, lambda: "Friday" in p.porEnviar)
    p.enviarRevision(); hasta(app, lambda: False, .6); assert salida(p, n) > 100
    p.abrirOpciones(True); assert "traducción escrita" in p.mediciones and "Experto" in p.mediciones
    p.terminar(); assert hasta(app, lambda: p.fase == "guardar", 20)
    assert not list(tmp_path.rglob("*.docx"))                        # no guarda sin permiso
    p.guardarActa(True); assert hasta(app, lambda: p.fase == "lista"); assert len(list(tmp_path.rglob("*.docx"))) == 1

def test_micro_cerrado_no_se_transmite(app, crear):
    p = crear(); p.revisar = False; p.iniciar(); hasta(app, lambda: p.estado.startswith("Inglés"))
    dice(app, p, 0, 2); hasta(app, lambda: False, 1); assert salida(p) < 5 and p.serv.n["en"] == 0
    p.hablar(True); dice(app, p, 0); p.hablar(False); assert hasta(app, lambda: salida(p) > 300)

def test_pausa_y_apagar_experto(app, crear):
    p = crear(); p.iniciar(); hasta(app, lambda: p.estado.startswith("Inglés"))
    p.pausar(True); dice(app, p, 5); hasta(app, lambda: False, 1); assert p.serv.n["es"] == 0 and p.frase == ""
    p.pausar(False); p.expertoActivo = False; dice(app, p, 5); assert hasta(app, lambda: p.frase != "")
    hasta(app, lambda: False, 1.5); assert not p.experto.turns

def test_modo_lectura_sin_cables(app, crear):
    al = {}
    class Cap:
        def close(self): al["cerrado"] = True
    def lectura(bloque, perder): al["b"] = bloque; return [Cap()]
    p = crear(cables=False, lectura=lectura); assert not p.sonidoListo and "modo lectura" in p.guiaSonido
    p.iniciar(); assert hasta(app, lambda: p.estado.startswith("Inglés")) and not p.puedeHablar
    for i in range(25): al["b"](escena.VOZ if i < 12 else escena.CALLA); hasta(app, lambda: False, .08)
    assert hasta(app, lambda: p.frase != "")
    p.hablar(True); assert not p.hablando
    p.terminar(); assert hasta(app, lambda: p.fase != "terminando", 15) and al["cerrado"]

def test_modos_tamano_y_recuerda_lugar(app, crear):
    p = crear(); w = p.ventana
    for m in ("burbuja", "conversacion", "experto", "traduccion"):
        p.cambiarModo(m); hasta(app, lambda: p.animacion.state() == p.animacion.State.Stopped, 2); hasta(app, lambda: False, .1)
        assert (w.width(), w.height()) == geo.TAMANOS[m]
    p.cambiarModo("experto"); p.cambiarModo("burbuja"); p.expandir(); assert p.modo == "experto"
    p.alternarVisible(); assert not w.isVisible(); p.alternarVisible(); assert w.isVisible()

def test_sin_claves(app, crear):
    p = crear(claves={"Nada": "x"}); p.iniciar(); assert p.preparar.isVisible() and p.fase == "lista"
    p.guardarClave("OpenAI", " abc "); assert hasta(app, lambda: p.hayClave and p.expertoListo)

def test_voz_despacio_conserva_el_tono():
    from voz import lento
    x = (np.sin(2 * np.pi * 220 * np.arange(48000) / 24000) * 8000).astype(np.int16); y = lento(x)
    assert 1.15 < len(y) / len(x) < 1.27
    f = np.abs(np.fft.rfft(y[2000:26000] * np.hanning(24000))).argmax(); assert abs(f - 220) < 8

def test_voces_de_ambos_servicios():
    import asyncio, base64, io, json, voz
    from websockets.asyncio.client import connect
    from websockets.asyncio.server import serve
    pcm = np.tile(escena.VOZ, 3).tobytes()
    class R(io.BytesIO): pass
    def abrir(pedido, timeout):
        assert b"Hello" in pedido.data and pedido.get_header("X-goog-api-key") == "k" and "k" not in pedido.full_url.split("?")[1:]
        return R(json.dumps({"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(b"RIFF1234WAVEfmt 0000data\0\0\0\0" + pcm).decode()}}]}}]}).encode())
    assert len(voz._muestras(voz._google("Hello", "k", abrir))) == 7200
    async def todo():
        async def h(ws):
            async for m in ws:
                if json.loads(m)["type"] == "response.create":
                    await ws.send(json.dumps({"type": "response.output_audio.delta", "delta": base64.b64encode(pcm).decode()}))
                    await ws.send('{"type":"response.done","response":{"status":"completed"}}')
        async with serve(h, "127.0.0.1", 0) as s:
            u = "ws://127.0.0.1:%d" % s.sockets[0].getsockname()[1]
            return await voz._openai("Hello", "k", lambda url, **k: connect(u, **k))
    assert asyncio.run(todo()) == pcm

def test_lectura_convierte_y_rellena_silencio():
    import types
    from lectura import SonidoDelPC, a_24k
    assert len(a_24k(np.zeros(9600, np.int16).tobytes(), 2, 48000)) == 2400 and len(a_24k(np.zeros(8820, np.int16).tobytes(), 2, 44100)) == 2400
    class F:
        activo = True
        def is_active(s): return s.activo
        def stop_stream(s): pass
        def close(s): pass
    class PA:
        def get_default_wasapi_loopback(s): return dict(index=1, maxInputChannels=2, defaultSampleRate=48000.)
        def open(s, stream_callback, **k): s.f = F(); s.cb = stream_callback; return s.f
        def terminate(s): pass
    pa, got, lost = PA(), [], []
    c = SonidoDelPC(types.SimpleNamespace(paContinue=0, paInt16=8), got.append, lost.append, pa)
    pa.cb(np.full(9600, 1000, np.int16).tobytes(), 4800, None, 0); time.sleep(.8)
    assert nivel(got[0]) == 1000 and len(got) > 2 and nivel(got[-1]) == 0
    pa.f.activo = False; time.sleep(.3); assert lost == ["sonido"]; c.close()
