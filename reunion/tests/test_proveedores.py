"""Sin claves, con una, con dos, con claves inválidas, sin cuota y sin red. Servicios simulados."""
import sys, time
from pathlib import Path
from urllib.error import URLError
import numpy as np
import pytest
sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
from PySide6.QtCore import QSettings
import deltax, escena
from expert import research
from expert.ia import IA, elegir_modelo
from proveedores import Fallo, Gestor
from test_flotante import app, dice, hasta  # noqa: F401

NOMBRES = ("Google", "OpenAI")


def gestor(claves, visto=None, **prefs):
    return Gestor(escena.Llaves(**claves), prefs.get, prefs.__setitem__, "s", escena.respuestas([] if visto is None else visto))


@pytest.fixture
def crear(app, tmp_path, monkeypatch):
    vivos, visto = [], []
    monkeypatch.setattr(research, "urlopen", escena.respuestas(visto))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    def f(claves, ini="a.ini", voz=None):
        a, s, llaves = escena.Audio(), escena.Servicio(escena.FRASES), escena.Llaves(**claves)
        p = deltax.Puente(a, s.conectar, llaves, None, QSettings(str(tmp_path / ini), QSettings.IniFormat),
                          None, voz or (lambda t: np.tile(escena.VOZ, 6)), abrir=escena.respuestas(visto))
        m = deltax.montar(p); p.colocar(); p.buscarEquipos(); p.ventana.show(); vivos.append((p, m))
        p.audio, p.serv, p.llaves_de_prueba, p.visto = a, s, llaves, visto
        return p
    yield f
    for p, _ in vivos:
        if p.sesion: p.sesion.detener()
        p.pulso.stop()


@pytest.mark.parametrize("nombre", NOMBRES)
def test_una_sola_clave_traduce_conversa_y_usa_experto(app, crear, tmp_path, nombre):
    p = crear({nombre: "buena"})
    assert p.motor == nombre and p.hayClave and p.expertoListo   # con una sola, esa queda como principal
    p.iniciar(); assert hasta(app, lambda: p.estado == "Inglés a español"), p.estado
    assert p.activo == nombre and p.activoEstado == "Conectado"
    dice(app, p, 5); assert hasta(app, lambda: p.frase != "")                       # Traducción
    assert hasta(app, lambda: p.tarjetas >= 1, 15), p.estado                        # Experto
    p.escribir("Enviamos la propuesta el viernes"); assert hasta(app, lambda: "Friday" in p.porEnviar)
    p.descartarRevision()
    p.cambiarModo("conversacion"); p.hablar(True); dice(app, p, 0); p.hablar(False)
    assert hasta(app, lambda: p.porEnviar != "")                                   # Conversación
    p.descartarRevision()
    doc = tmp_path / "datos.txt"; doc.write_text("Empezamos en Panamá.", encoding="utf-8")
    p.agregarDocumentos([doc.as_uri()]); assert hasta(app, lambda: p.documentos == "datos.txt"), p.documentos
    p.terminar(); assert hasta(app, lambda: p.fase == "guardar", 20)
    p.guardarActa(True); assert hasta(app, lambda: p.fase == "lista")
    assert {v[0] for v in p.visto} == {nombre}                                     # nunca se llamó al otro


def test_sin_claves_se_puede_configurar(app, crear):
    p = crear({})
    assert not p.hayClave and p.ventana.isVisible() and p.activoEstado == "Sin clave"
    p.abrirOpciones(True); p.abrirPreparar(); assert p.preparar.isVisible()
    p.iniciar(); assert p.fase == "lista" and p.visto == []


@pytest.mark.parametrize("nombre", NOMBRES)
def test_clave_invalida_no_reemplaza(app, crear, nombre):
    p = crear({nombre: "buena"})
    p.guardarClave(nombre, "mala"); assert hasta(app, lambda: "no es válida" in p.avisoClave)
    assert p.llaves_de_prueba.k[nombre] == "buena" and p.hayClave
    otro = "Google" if nombre == "OpenAI" else "OpenAI"
    p.guardarClave(otro, "mala"); assert hasta(app, lambda: otro in p.avisoClave and "no es válida" in p.avisoClave)
    assert otro not in p.llaves_de_prueba.k


def test_dos_claves_se_cambian_y_eliminan_por_separado_y_persisten(app, crear):
    p = crear({})
    for n in NOMBRES:
        p.guardarClave(n, "clave-" + n); assert hasta(app, lambda: n in p.llaves_de_prueba.k and not p.comprobando)
    p.motor = "OpenAI"; p.elegirSecundario("Google"); p.autorizarCambio(True)
    p.guardarClave("Google", "nueva"); assert hasta(app, lambda: p.llaves_de_prueba.k["Google"] == "nueva")
    assert p.llaves_de_prueba.k["OpenAI"] == "clave-OpenAI"
    otra = crear(p.llaves_de_prueba.k)                       # se vuelve a abrir el programa
    assert (otra.motor, otra.secundario, otra.automatico, otra.hayClave) == ("OpenAI", "Google", True, True)
    otra.borrarClave("OpenAI")
    assert otra.llaves_de_prueba.k == {"Google": "nueva"} and otra.motor == "Google" and otra.secundario == ""


@pytest.mark.parametrize("principal,secundario", [NOMBRES, NOMBRES[::-1]])
@pytest.mark.parametrize("caso", ["agotada", "caida"])
def test_cambia_solo_si_esta_autorizado(app, crear, principal, secundario, caso):
    p = crear({principal: caso, secundario: "buena"}, ini=caso + principal + ".ini")
    p.motor = principal; p.elegirSecundario(secundario)
    p.iniciar()
    if caso == "agotada":
        assert hasta(app, lambda: p.fase == "lista", 20)    # sin autorización no usa el otro
        assert p.serv.proveedores.count(secundario) == 0 and p.tono == "mal" and p.activoEstado == "Sin cuota o saldo"
    else:
        assert not hasta(app, lambda: "Conectado" == p.activoEstado, 5) and p.activo == principal
        p.terminar(); assert hasta(app, lambda: p.fase == "lista", 20)
    p.autorizarCambio(True); p.iniciar()
    assert hasta(app, lambda: p.activo == secundario and p.activoEstado == "Conectado", 30), (p.activo, p.activoEstado, p.estado)
    dice(app, p, 5); assert hasta(app, lambda: p.frase != "")
    assert hasta(app, lambda: p.tarjetas >= 1, 20), p.estado   # Experto también siguió con el secundario


def test_peticiones_de_experto_y_voz_cambian_de_proveedor():
    visto = []
    g = gestor({"Google": "agotada", "OpenAI": "buena"}, visto, motor="Google", secundario="OpenAI", automatico=True)
    assert g.ejecutar(lambda p, c: p) == "Google"
    def voz(p, c):
        if p == "Google": raise Fallo("cuota", p)
        return p
    assert g.ejecutar(voz) == "OpenAI" and g.activo == "OpenAI" and g.estado("Google") == "cuota"
    assert g.orden()[0] == "OpenAI"


def test_sin_autorizacion_o_con_clave_invalida_no_cambia():
    def cuota(p, c): raise Fallo("cuota", p)
    g = gestor({"Google": "a", "OpenAI": "b"}, motor="Google", secundario="OpenAI")
    with pytest.raises(Fallo) as e: g.ejecutar(cuota)
    assert e.value.proveedor == "Google"
    def clave(p, c): raise Fallo("clave", p)
    g.automatico, g.caidos = True, {}
    with pytest.raises(Fallo) as e: g.ejecutar(clave)
    assert e.value.proveedor == "Google"
    g.caidos = {}
    with pytest.raises(Fallo) as e: g.ejecutar(cuota)
    assert e.value.proveedor == "OpenAI"   # ambos agotados: se informa, sin bucle


def test_validacion():
    g = gestor({})
    assert [g.guardar("OpenAI", k) for k in ("mala", "caida", "buena")] == ["clave", "conexion", "ok"]


def test_modelo_segun_la_cuenta():
    m = lambda *n: [{"name": "models/" + x, "supportedGenerationMethods": ["generateContent"]} for x in n]
    assert elegir_modelo(m("gemini-2.5-flash", "gemini-3.8-flash", "gemini-3.8-flash-lite-tts")) == "gemini-3.8-flash"
    assert elegir_modelo(m("gemini-3.8-flash", "gemini-flash-latest")) == "gemini-flash-latest"
    assert elegir_modelo(m("gemini-4-live-translate", "gemini-helium")) == "gemini-helium"
