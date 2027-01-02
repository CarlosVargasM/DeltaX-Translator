"""DeltaX Translator para Windows: ventana flotante con traducción de voz y Experto."""
import os
import queue
import sys
import threading
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import (Property, QAbstractNativeEventFilter, QEasingCurve, QObject, QPoint, QRect, QSettings, QSize,
                            QTimer, QUrl, QVariantAnimation, Qt, Signal, Slot)
from PySide6.QtGui import QAction, QCursor, QFontDatabase, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

import dispositivos
import geometria as geo
from expert.ia import IA
from expert.listening import Phrases, explain
from expert.live import Documents, LiveMeeting
from interprete import A16k
from modelos import Filas
from proveedores import ESTADOS, NOMBRES, Fallo, Gestor, urlopen, validar
from sesion import Sesion

AQUI = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
SERVICIO = "DeltaX Reuniones"  # el mismo nombre que ya usa la versión anterior: conserva las claves
IDIOMA = {"es": "español", "en": "inglés"}
PAUSA_FRASE = 1.6


def propiedad(tipo, nombre, inicial=None, al_cambiar=None, guardar=False):
    """Propiedad QML con aviso. Devuelve (Property, Signal)."""
    senal = Signal()

    def leer(self):
        return self._v.get(nombre, inicial)

    def escribir(self, valor):
        if self._v.get(nombre, inicial) != valor:
            self._v[nombre] = valor
            if guardar:
                self.ajustes.setValue(nombre, valor)
            getattr(self, nombre + "Cambio").emit()
            if al_cambiar:
                getattr(self, al_cambiar)()
    return Property(tipo, leer, escribir, notify=senal), senal


class Iconos(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.Pixmap)

    def requestPixmap(self, ident, tamano, pedido):
        nombre, color = ident.split("/")
        svg = (AQUI / "ventana" / "iconos" / (nombre + ".svg")).read_text(encoding="utf-8")
        svg = svg.replace("currentColor", "#" + color).replace('stroke-width="2"', 'stroke-width="1.75"')
        mapa = QPixmap(pedido if pedido.width() > 0 else QSize(48, 48))
        mapa.fill(Qt.transparent)
        p = QPainter(mapa)
        QSvgRenderer(svg.encode()).render(p)
        p.end()
        return mapa


class Atajos(QAbstractNativeEventFilter):
    """Ctrl+Shift+D muestra u oculta; Ctrl+Shift+Espacio habla. Funcionan con Meet al frente."""

    def __init__(self, acciones):
        super().__init__()
        self.acciones, self.activos = acciones, []
        if sys.platform == "win32":
            import ctypes
            self.user32 = ctypes.windll.user32
            for n, tecla in enumerate((0x44, 0x20), 1):
                if self.user32.RegisterHotKey(None, n, 0x0002 | 0x0004 | 0x4000, tecla):
                    self.activos.append(n)

    def nativeEventFilter(self, tipo, mensaje):
        if tipo == b"windows_generic_MSG":
            from ctypes import wintypes
            m = wintypes.MSG.from_address(int(mensaje))
            if m.message == 0x0312 and 1 <= m.wParam <= 2:
                self.acciones[m.wParam - 1]()
                return True, 0
        return False, 0


class Escucha:
    """Lleva la misma voz de la reunión a Experto, sin abrir otro micrófono ni demorar la traducción."""

    def __init__(self, experto):
        self.experto, self.cola = experto, queue.SimpleQueue()
        self.hilo = threading.Thread(target=self._correr, daemon=True)
        self.hilo.start()

    def __call__(self, quien, bloque):
        self.cola.put((quien, bloque))

    def _correr(self):
        partes = {}
        while True:
            dato = self.cola.get()
            if dato is None:
                break
            quien, bloque = dato
            reducir, frases = partes.setdefault(quien, (A16k(), Phrases()))
            for frase in frases.feed(np.frombuffer(reducir(np.ascontiguousarray(bloque).tobytes()), np.int16)):
                self.experto.hear(quien, frase)
        for quien, (_, frases) in partes.items():
            ultima = frases.flush()
            if ultima is not None:
                self.experto.hear(quien, ultima)

    def cerrar(self):
        self.cola.put(None)
        self.hilo.join(3)


class Puente(QObject):
    evento = Signal(str, object)          # llega de otros hilos; Qt lo entrega en la pantalla
    listoHilo = Signal(object, object, object)

    modo, modoCambio = propiedad(str, "modo", "traduccion")
    opciones, opcionesCambio = propiedad(bool, "opciones", False)
    fase, faseCambio = propiedad(str, "fase", "lista")
    estado, estadoCambio = propiedad(str, "estado", "Listo")
    tono, tonoCambio = propiedad(str, "tono", "ok")
    nivel, nivelCambio = propiedad(float, "nivel", 0.0)
    nivelYo, nivelYoCambio = propiedad(float, "nivelYo", 0.0)
    frase, fraseCambio = propiedad(str, "frase", "")
    anterior, anteriorCambio = propiedad(str, "anterior", "")
    invitacion, invitacionCambio = propiedad(str, "invitacion", "")
    invitacionExperto, invitacionExpertoCambio = propiedad(str, "invitacionExperto", "")
    hablando, hablandoCambio = propiedad(bool, "hablando", False)
    pausada, pausadaCambio = propiedad(bool, "pausada", False)
    puedeHablar, puedeHablarCambio = propiedad(bool, "puedeHablar", False)
    motivoSinVoz, motivoSinVozCambio = propiedad(str, "motivoSinVoz", "Para hablar en la reunión faltan los cables virtuales")
    revisar, revisarCambio = propiedad(bool, "revisar", True, "_pasar", True)
    paraTodos, paraTodosCambio = propiedad(bool, "paraTodos", False, "_pasar")
    expertoActivo, expertoActivoCambio = propiedad(bool, "expertoActivo", True, "_experto", True)
    expertoListo, expertoListoCambio = propiedad(bool, "expertoListo", False)
    porEnviar, porEnviarCambio = propiedad(str, "porEnviar", "")
    traduciendoTexto, traduciendoTextoCambio = propiedad(bool, "traduciendoTexto", False)
    enviandoVoz, enviandoVozCambio = propiedad(bool, "enviandoVoz", False)
    tarjeta, tarjetaCambio = propiedad("QVariantMap", "tarjeta", {})
    tarjetas, tarjetasCambio = propiedad(int, "tarjetas", 0)
    posicion, posicionCambio = propiedad(int, "posicion", 0)
    nuevas, nuevasCambio = propiedad(int, "nuevas", 0)
    pensando, pensandoCambio = propiedad(bool, "pensando", False)
    copiada, copiadaCambio = propiedad(bool, "copiada", False)
    estilo, estiloCambio = propiedad(str, "estilo", "Profesional", None, True)
    guardando, guardandoCambio = propiedad(bool, "guardando", False)
    mediciones, medicionesCambio = propiedad(str, "mediciones", "")
    ayudaAtajos, ayudaAtajosCambio = propiedad(str, "ayudaAtajos", "")
    miIdioma, miIdiomaCambio = propiedad(str, "miIdioma", "español")
    otroIdioma, otroIdiomaCambio = propiedad(str, "otroIdioma", "inglés")
    opacidad, opacidadCambio = propiedad(float, "opacidad", 0.8, None, True)
    siempreVisible, siempreVisibleCambio = propiedad(bool, "siempreVisible", True, None, True)
    acoplar, acoplarCambio = propiedad(bool, "acoplar", True, None, True)
    motor, motorCambio = propiedad(str, "motor", "Google", "_motor", True)
    secundario, secundarioCambio = propiedad(str, "secundario", "")
    automatico, automaticoCambio = propiedad(bool, "automatico", False)
    proveedores, proveedoresCambio = propiedad("QVariantList", "proveedores", [])
    activo, activoCambio = propiedad(str, "activo", "Google")
    activoEstado, activoEstadoCambio = propiedad(str, "activoEstado", "Sin clave")
    activoMal, activoMalCambio = propiedad(bool, "activoMal", False)
    comprobando, comprobandoCambio = propiedad(bool, "comprobando", False)
    avisoClave, avisoClaveCambio = propiedad(str, "avisoClave", "")
    hayClave, hayClaveCambio = propiedad(bool, "hayClave", False)
    sonidoListo, sonidoListoCambio = propiedad(bool, "sonidoListo", False)
    guiaSonido, guiaSonidoCambio = propiedad(str, "guiaSonido", "")
    microfonos, microfonosCambio = propiedad("QVariantList", "microfonos", [])
    salidas, salidasCambio = propiedad("QVariantList", "salidas", [])
    microfono, microfonoCambio = propiedad(int, "microfono", 0)
    salida, salidaCambio = propiedad(int, "salida", 0)
    probando, probandoCambio = propiedad(bool, "probando", False)
    resultadoPrueba, resultadoPruebaCambio = propiedad(str, "resultadoPrueba", "")
    pruebaMal, pruebaMalCambio = propiedad(bool, "pruebaMal", False)
    objetivo, objetivoCambio = propiedad(str, "objetivo", "")
    documentos, documentosCambio = propiedad(str, "documentos", "Sin documentos")
    leyendo, leyendoCambio = propiedad(bool, "leyendo", False)
    resumenListo, resumenListoCambio = propiedad(str, "resumenListo", "")

    def __init__(self, sd, conectar, llaves, lectura=None, ajustes=None, crear_experto=None, voz=None, abrir=urlopen):
        super().__init__()
        self._v = {}
        self.sd, self.conectar, self.llaves, self.lectura = sd, conectar, llaves, lectura
        self.ajustes = ajustes or QSettings("DeltaX", "Translator")
        for nombre, tipo in (("revisar", bool), ("expertoActivo", bool), ("opacidad", float), ("siempreVisible", bool),
                             ("acoplar", bool), ("motor", str), ("estilo", str)):
            if self.ajustes.contains(nombre):
                self._v[nombre] = self.ajustes.value(nombre, type=tipo)
        self.gestor = Gestor(llaves, lambda n, d: self.ajustes.value(n, d), self.ajustes.setValue, SERVICIO, abrir)
        self.gestor.al_cambiar = lambda: self.evento.emit("proveedores", None)
        self._v["motor"] = self.gestor.principal
        self.crear_experto = crear_experto or self._crear_experto
        self.voz = voz or self._voz
        self.lineas = Filas(["quien", "hora", "texto", "original", "mio"], self)
        self.ventana = self.preparar = None
        self.sesion = self.experto = self.escucha = self.docs = self.voces = None
        self.mio, self.otro = "es", "en"
        self.lista, self.cables = [], []
        self.pila = []            # tarjetas de Experto
        self.abiertas = {}        # línea que se está escribiendo por persona
        self.revision = None      # {"texto", "voz"} pendiente de permiso
        self.agarre = None
        self.evento.connect(self._evento)
        self.listoHilo.connect(lambda f, r, e: f(r, e))
        self.animacion = QVariantAnimation(self)
        self.animacion.valueChanged.connect(lambda r: self.ventana and self.ventana.setGeometry(r))
        self.pulso = QTimer(self, interval=50, timeout=self._pulso)
        self.pulso.start()
        self.guardar_lugar = QTimer(self, interval=600, singleShot=True, timeout=self._guardar_lugar)
        self._claves()
        self._textos()

    def _en_hilo(self, trabajo, listo):
        def correr():
            try:
                r, e = trabajo(), None
            except Exception as error:
                r, e = None, error
            self.listoHilo.emit(listo, r, e)
        threading.Thread(target=correr, daemon=True).start()

    def decir(self, texto, tono="ok"):
        self.estado, self.tono = texto, tono

    # ---- Ventana ----
    def _zona(self):
        r = self.ventana.screen().availableGeometry()
        return r.x(), r.y(), r.width(), r.height()

    def _clase(self):
        return "opciones" if self.opciones else "guardar" if self.fase == "guardar" and self.modo != "burbuja" else self.modo

    def _tamano(self, clase):
        guardado = self.ajustes.value("tamano/" + clase)
        an, al = (int(v) for v in guardado.split("x")) if guardado else geo.TAMANOS[clase]
        z = self._zona()
        return min(an, z[2]), min(al, z[3])

    def colocar(self):
        """Primera posición: la última usada o arriba a la derecha, lejos de los botones de la reunión."""
        an, al = self._tamano(self._clase())
        lugar = self.ajustes.value("lugar")
        if lugar:
            x, y = (int(v) for v in lugar.split(","))
            pantalla = QGuiApplication.screenAt(QPoint(x + 20, y + 20))
            if pantalla:
                self.ventana.setScreen(pantalla)
        z = self._zona()
        if not lugar:
            x, y = z[0] + z[2] - an - 16, z[1] + 16
        x, y = geo.dentro(x, y, an, al, z)
        self.ventana.setGeometry(x, y, an, al)

    def _ajustar(self):
        if not self.ventana:
            return
        g = self.animacion.endValue() if self.animacion.state() == QVariantAnimation.Running else self.ventana.geometry()
        nan, nal = self._tamano(self._clase())
        x, y = geo.redimensionar(g.x(), g.y(), g.width(), g.height(), nan, nal, self._zona())
        self._animar(QRect(x, y, nan, nal))

    def _animar(self, destino, ms=240):
        self.animacion.stop()
        inicio = self.ventana.geometry()
        self.animacion.setStartValue(inicio)
        self.animacion.setEndValue(destino)
        self.animacion.setDuration(int(ms * self.ritmo))
        self.animacion.setEasingCurve(QEasingCurve.OutCubic)
        self.animacion.start()
        self.guardar_lugar.start()

    ritmo = 1.0
    calmaCambio = Signal()

    @Property(float, notify=calmaCambio)
    def compas(self):
        return self.ritmo

    def _guardar_lugar(self):
        g = self.ventana.geometry()
        self.ajustes.setValue("lugar", "%d,%d" % (g.x(), g.y()))

    @Slot()
    def tomar(self):
        self.animacion.stop()
        self.agarre = (QCursor.pos(), self.ventana.geometry())

    @Slot(result=bool)
    def mover(self):
        d = QCursor.pos() - self.agarre[0]
        if d.manhattanLength() < 5 and self.ventana.position() == self.agarre[1].topLeft():
            return False
        self.ventana.setPosition(self.agarre[1].topLeft() + d)
        return True

    @Slot()
    def soltar(self):
        g, z = self.ventana.geometry(), self._zona()
        x, y = geo.dentro(g.x(), g.y(), g.width(), g.height(), z)
        if self.acoplar:
            x, y = geo.acoplar(x, y, g.width(), g.height(), z)
        self._animar(QRect(x, y, g.width(), g.height()), 180)

    @Slot()
    def estirar(self):
        d, g, z = QCursor.pos() - self.agarre[0], self.agarre[1], self._zona()
        man, mal = geo.MINIMOS.get(self._clase(), geo.TAMANOS[self._clase()])
        self.ventana.resize(max(man, min(g.width() + d.x(), z[0] + z[2] - g.x())),
                            max(mal, min(g.height() + d.y(), z[1] + z[3] - g.y())))

    @Slot()
    def soltarTamano(self):
        if self._clase() in geo.MINIMOS:
            self.ajustes.setValue("tamano/" + self._clase(), "%dx%d" % (self.ventana.width(), self.ventana.height()))

    @Slot(str)
    def cambiarModo(self, modo):
        if modo == "burbuja" and self.modo != "burbuja":
            self.previo = self.modo
        self.opciones = False
        self.modo = modo
        if modo == "experto":
            self.nuevas = 0
        self._ajustar()

    previo = "traduccion"

    @Slot()
    def expandir(self):
        self.cambiarModo("experto" if self.nuevas else self.previo)

    @Slot(bool)
    def abrirOpciones(self, si):
        self._medir()
        self.opciones = si
        self._ajustar()

    @Slot()
    def alternarVisible(self):
        if self.ventana.isVisible():
            self.ventana.hide()
        else:
            self.ventana.show()
            self.ventana.raise_()

    @Slot()
    def abrirPreparar(self):
        self.preparar.show()
        self.preparar.raise_()
        self.preparar.requestActivate()

    @Slot()
    def listo(self):
        self.opciones = False
        self.ventana.show()
        self._ajustar()

    @Slot()
    def pedirSalir(self):
        if self.fase == "activa":
            self.saliendo = True
            self.terminar()
        elif self.fase == "guardar":
            self.cambiarModo("traduccion")
        elif self.fase == "lista":
            QGuiApplication.quit()

    saliendo = False

    # ---- Preparación ----
    def _motor(self):
        self.gestor.principal = self.motor

    def _claves(self):
        g = self.gestor
        g.ajustar()
        self._v_si_cambia("motor", g.principal)
        self.secundario, self.automatico = g.secundario, g.automatico
        self.hayClave = self.expertoListo = bool(g.orden())
        self.proveedores = [{"nombre": p, "clave": bool(g.clave(p)), "estado": ESTADOS[g.estado(p)],
                             "mal": g.estado(p) not in ("sin_clave", "guardada", "ok")} for p in NOMBRES]
        estado = g.estado(g.activo)
        self.activo, self.activoEstado = g.activo, ESTADOS[estado]
        self.activoMal = estado not in ("guardada", "ok")
        self._textos()

    def _v_si_cambia(self, nombre, valor):
        if self._v.get(nombre) != valor:
            self._v[nombre] = valor
            getattr(self, nombre + "Cambio").emit()

    def _ev_proveedores(self, _):
        self._claves()

    @Slot(str, str)
    def guardarClave(self, motor, valor):
        if self.comprobando or not valor.strip():
            return
        self.comprobando, self.avisoClave = True, "Comprobando la clave de %s" % motor

        def listo(estado, e):
            self.comprobando = False
            if e:
                self.avisoClave = "Windows no pudo guardar la clave"
                self.decir(self.avisoClave, "mal")
            elif estado == "clave":
                self.avisoClave = "La clave de %s no es válida. No se guardó." % motor
            elif estado == "ok":
                self.avisoClave = "Clave de %s guardada y comprobada." % motor
            else:
                self.avisoClave = "Clave de %s guardada. No se pudo comprobar: %s." % (motor, ESTADOS[estado].lower())
            self._claves()
        self._en_hilo(lambda: self.gestor.guardar(motor, valor), listo)

    @Slot(str)
    def comprobarClave(self, motor):
        if self.comprobando:
            return
        self.comprobando, self.avisoClave = True, "Comprobando la clave de %s" % motor

        def listo(estado, e):
            self.comprobando = False
            self.avisoClave = "%s: %s." % (motor, ESTADOS["servicio" if e else estado])
            self._claves()
        self._en_hilo(lambda: self.gestor.comprobar(motor), listo)

    @Slot(str)
    def borrarClave(self, motor):
        try:
            self.gestor.borrar(motor)
            self.avisoClave = "Clave de %s eliminada." % motor
        except Exception:
            self.avisoClave = "Windows no pudo eliminar la clave"
        self._claves()

    @Slot(str)
    def elegirSecundario(self, motor):
        self.gestor.secundario = motor
        self._claves()

    @Slot(bool)
    def autorizarCambio(self, si):
        self.gestor.automatico = si
        self._claves()

    def _textos(self):
        self.miIdioma, self.otroIdioma = IDIOMA[self.mio], IDIOMA[self.otro]
        if self.fase == "activa":
            self.invitacion = "Escuchando. Aquí verás en %s lo que digan en %s." % (self.miIdioma, self.otroIdioma)
        elif not self.hayClave:
            self.invitacion = "Falta una clave de Google u OpenAI. Agrégala en Opciones, Preparación."
        else:
            self.invitacion = "Entra a tu reunión y pulsa el botón verde para empezar."
        self.invitacionExperto = ("Experto necesita una clave de Google u OpenAI. Agrégala en Preparación." if not self.expertoListo
                                  else "Experto está apagado. Enciéndelo en Opciones." if not self.expertoActivo
                                  else "Cuando pregunten algo, aquí verás la pregunta y qué responder. Solo tú lo ves.")
        voz = "Podrás oír y hablar" if self.sonidoListo else "Modo lectura: verás la traducción escrita"
        self.resumenListo = voz if self.hayClave else "Sin claves: puedes mirar la ventana, pero no traducir"

    @Slot()
    def buscarEquipos(self):
        if self.fase != "lista" or self.sd is None:
            return
        try:
            self.sd._terminate()
            self.sd._initialize()
            self.lista, entrada, salida = dispositivos.listar(self.sd)
        except Exception:
            self.lista, entrada, salida = [], None, None
        self.mics = dispositivos.ordenar(self.lista, entrada, "entrada")
        self.sals = dispositivos.ordenar(self.lista, salida, "salida")
        self.microfonos = [d["nombre"] for d in self.mics] or ["Sin datos"]
        self.salidas = [d["nombre"] for d in self.sals] or ["Sin datos"]
        self.microfono = self.salida = 0
        self.cables = dispositivos.cables(self.lista)
        self.sonidoListo = len(self.cables) == 2 and bool(self.mics and self.sals)
        if len(self.cables) == 2:
            self.guiaSonido = "En el audio de tu reunión elige:\nMicrófono: %s\nAltavoz: %s" % (
                self.cables[0]["output"]["nombre"], self.cables[1]["input"]["nombre"])
        else:
            self.guiaSonido = ("Sin cables virtuales funciona el modo lectura: ves la traducción y las respuestas, y tú las dices. "
                               "Para que además te oigan en %s, instala VB-CABLE y Hi-Fi Cable desde vb-audio.com." % self.otroIdioma)
        self._textos()

    mics, sals = [], []

    def _equipos(self):
        hacia, desde = self.cables
        return dict(microfono=self.mics[self.microfono]["id"], audifonos=self.sals[self.salida]["id"],
                    hacia=hacia["input"]["id"], hacia_lee=hacia["output"]["id"],
                    desde=desde["output"]["id"], desde_escribe=desde["input"]["id"])

    @Slot()
    def probarSonido(self):
        if not self.sonidoListo:
            self.pruebaMal, self.resultadoPrueba = True, "Faltan los cables virtuales"
            return
        from reunion import probar
        self.probando, self.pruebaMal, self.resultadoPrueba = True, False, "Di algo ahora"
        equipos = self._equipos()

        def listo(r, e):
            self.probando = False
            fallas, voz = r or (["el equipo de audio"], True)
            self.pruebaMal = bool(e or fallas or not voz)
            self.resultadoPrueba = ("No llega sonido por " + " ni por ".join(fallas) if fallas
                                    else "Sonido correcto" if voz else "No se oye tu micrófono")
        self._en_hilo(lambda: probar(self.sd, equipos), listo)

    @Slot("QVariantList")
    def agregarDocumentos(self, urls):
        rutas = [QUrl(u).toLocalFile() for u in urls]
        docs = self.docs = self.docs or Documents(IA(self.gestor))
        self.leyendo = True

        def trabajo():
            malos = []
            for ruta in rutas:
                try:
                    docs.add(ruta)
                except Exception:
                    malos.append(Path(ruta).name)
            return malos

        def listo(malos, e):
            self.leyendo = False
            self.documentos = (", ".join(docs.names) or "Sin documentos") + (
                ". No se pudo leer: " + ", ".join(malos) if malos else "")
        self._en_hilo(trabajo, listo)

    @Slot()
    def intercambiar(self):
        if self.fase == "lista":
            self.mio, self.otro = self.otro, self.mio
            self._textos()

    # ---- Reunión ----
    def _crear_experto(self, avisar):
        from expert.voices import Voices
        ia = IA(self.gestor)
        return LiveMeeting(ia.pensar, ia.transcribir, avisar, objective=self.objetivo.strip(),
                           documents=self.docs, voices=Voices(self.voces) if self.voces else None, style=self.estilo)

    @Slot()
    def iniciar(self):
        if self.fase != "lista":
            return
        self.gestor.caidos = {}  # cada reunión vuelve a intentar primero con el principal
        self.relevado = ""
        if not self.gestor.orden():
            self.abrirPreparar()
            return
        lectura = None if self.sonidoListo else self.lectura
        if not self.sonidoListo and not lectura:
            self.decir("No encuentro el sonido de la reunión", "mal")
            self.abrirPreparar()
            return
        self.lineas.vaciar()
        self.abiertas, self.pila, self.revision, self.filas_turno = {}, [], None, {}
        self.frase = self.anterior = self.porEnviar = ""
        self.tarjeta, self.tarjetas, self.posicion, self.nuevas = {}, 0, 0, 0
        equipos = self._equipos() if self.sonidoListo else {
            "audifonos": self.sals[self.salida]["id"] if self.sals else None}
        motor = self.gestor.activo
        self.sesion = Sesion(self.conectar, motor, self.gestor.clave(motor), equipos, self.evento.emit, self.sd, lectura,
                             self.mio, self.otro, self.gestor)
        self.puedeHablar = self.sonidoListo
        self.fase = "activa"
        self.comienzo = time.monotonic()
        self._pasar()
        self._experto()
        self.sesion.iniciar()
        self.decir("Conectando", "aviso")
        self._textos()

    def _pasar(self):
        if self.sesion:
            self.sesion.revisar, self.sesion.para_todos = self.revisar, self.paraTodos

    def _experto(self):
        """Enciende o apaga Experto, también a mitad de la reunión."""
        if self.fase == "activa":
            if self.expertoActivo and self.expertoListo and self.escucha is None:
                if self.experto is None:
                    self.experto = self.crear_experto(lambda t, d: self.evento.emit("x_" + t, d))
                self.escucha = Escucha(self.experto)
                self.sesion.oyente = self.escucha
            elif not self.expertoActivo and self.escucha is not None:
                self.sesion.oyente = None
                self.escucha.cerrar()
                self.escucha = None
        self._textos()

    @Slot(bool)
    def pausar(self, si):
        if self.sesion:
            self.hablar(False)
            self.sesion.pausada = self.pausada = si
            self.decir("En pausa. No escucha" if si else self._bien(), "aviso" if si else "ok")

    relevado = ""

    def _bien(self):
        return "%s a %s" % (self.otroIdioma.capitalize(), self.miIdioma) + (" · " + self.relevado if self.relevado else "")

    def _ev_proveedor(self, nombre):
        self.relevado = nombre
        self.decir("Cambiando a " + nombre, "aviso")

    @Slot(bool)
    def hablar(self, si):
        if not self.sesion or not self.puedeHablar or si == self.hablando or (si and self.pausada):
            return
        if si:
            self.descartarRevision()
        self.sesion.hablar(si)
        self.hablando = si

    @Slot()
    def terminar(self):
        if self.fase != "activa":
            return
        self.hablar(False)
        self._medir()
        self.fase, self.opciones = "terminando", False
        self._ajustar()
        self.decir("Terminando la última frase", "aviso")
        self.sesion.detener()

    def _evento(self, tipo, dato):
        funcion = getattr(self, "_ev_" + tipo, None)
        if funcion:
            funcion(dato)

    def _ev_estado(self, valor):
        if self.fase == "activa" and not self.pausada:
            if valor == "activo":
                self.decir(self._bien())
            elif valor == "reconectando":
                self.decir("Reconectando", "aviso")

    def _ev_texto(self, dato):
        quien, texto = dato
        ahora = time.monotonic()
        linea = self.abiertas.get(quien)
        larga = linea and len(linea["texto"]) > 160 and linea["texto"].rstrip()[-1:] in ".?!"
        if linea and ahora - linea["cuando"] < PAUSA_FRASE and not larga:
            linea["texto"] += texto
        else:
            linea = self.abiertas[quien] = {"texto": texto.lstrip(), "desde": ahora, "fila": None}
            if quien == "reunion" and self.frase:
                self.anterior = self.frase
        linea["cuando"] = ahora
        if quien == "reunion":
            self.frase = linea["texto"]
        if quien == "yo" and self.sesion and self.sesion.espera_permiso():
            if self.sesion.permiso == "tirar":
                return
            self.revision = self.revision if self.revision and self.revision.get("mio") else {"texto": "", "voz": None, "mio": True}
            self.revision["texto"] += texto
            self.porEnviar = self.revision["texto"].strip()
            return
        if linea["fila"] is None:
            linea["fila"] = self._linea("Tú, en " + self.otroIdioma if quien == "yo" else "Reunión", linea["texto"], mio=quien == "yo")
        else:
            self.lineas.cambiar(linea["fila"], texto=linea["texto"])

    def _linea(self, quien, texto, original="", mio=False):
        return self.lineas.agregar({"quien": quien, "hora": time.strftime("%H:%M"), "texto": texto, "original": original, "mio": mio})

    def _ev_fin(self, motivo):
        self.sesion, escucha, self.escucha = None, self.escucha, None
        self.hablando = self.pausada = self.puedeHablar = False
        self.porEnviar = ""
        self.motivo = motivo
        if self.experto:
            self.decir("Cerrando", "aviso")

            def cerrar():
                if escucha:
                    escucha.cerrar()
                self.experto.stop()
            self._en_hilo(cerrar, lambda r, e: self._cierre())
        else:
            self._cierre()

    motivo = ""

    def _cierre(self):
        hay = bool(self.experto and self.experto.turns)
        self.decir(self.motivo or "Reunión terminada", "mal" if self.motivo else "ok")
        self.fase = "guardar" if hay else "lista"
        if not hay:
            self.experto = None
            if self.saliendo:
                QGuiApplication.quit()
        elif self.modo == "burbuja":
            self.modo = "traduccion"
        self._textos()
        self._ajustar()

    @Slot(bool)
    def guardarActa(self, si):
        experto = self.experto

        def fin(ruta, e):
            self.guardando = False
            self.experto, self.fase = None, "lista"
            self.decir("No se pudo guardar el acta" if e else "Acta guardada en Documentos" if ruta else "Reunión borrada",
                       "mal" if e else "ok")
            self.lineas.vaciar()
            self.pila, self.tarjeta, self.tarjetas, self.frase, self.anterior = [], {}, 0, "", ""
            self._textos()
            self._ajustar()
            if self.saliendo:
                QTimer.singleShot(900, QGuiApplication.quit)
        if not si:
            return fin(None, None)
        self.guardando = True

        def trabajo():
            try:
                acta = experto.minutes()
            except Exception:
                acta = None  # la conversación se guarda aunque falle el resumen
            return experto.save(Path.home() / "Documents" / "DeltaX Translator", acta)
        self._en_hilo(trabajo, fin)

    # ---- Experto ----
    def _ev_x_turn(self, t):
        """Pone el original debajo de su traducción; si no se tradujo, agrega lo dicho tal cual."""
        if t["source"] == "Yo":
            return
        linea = self.abiertas.get("reunion")
        reciente = linea and linea["fila"] is not None and time.monotonic() - linea["cuando"] < 8
        if reciente:
            fila = linea["fila"]
            previo = self.lineas.filas[fila]["original"]
            self.lineas.cambiar(fila, original=(previo + " " + t["text"]).strip())
            self.filas_turno[t["id"]] = fila
        else:
            self.filas_turno[t["id"]] = self._linea("Reunión", t["text"])

    def _ev_x_speaker(self, d):
        for n in d["ids"]:
            fila = self.filas_turno.get(n)
            if fila is not None and fila < len(self.lineas.filas):
                self.lineas.cambiar(fila, quien=d["speaker"])

    def _ev_x_answer(self, c):
        if self.sesion and c.get("at"):
            self.sesion.medidor.llego("experto", c["at"])
        c["origen"] = {"documents": "Fuente: " + ", ".join(c["sources"]), "conversation": "Según la conversación",
                       "general": "Sin respaldo en tus documentos. Verifícala antes de decirla."}[c["basis"]]
        c.pop("at", None)
        viendo = self.posicion == len(self.pila)
        self.pila.append(c)
        self.tarjetas = len(self.pila)
        if viendo:
            self.posicion = self.tarjetas
            self.tarjeta = dict(c)
        if self.modo != "experto" or not viendo:
            self.nuevas += 1

    def _ev_x_problem(self, d):
        self.decir("Experto: " + d["text"], "mal" if d["fatal"] else "aviso")

    def _ev_x_ok(self, _):
        if self.fase == "activa" and not self.pausada:
            self.decir(self._bien())

    @Slot(int)
    def irTarjeta(self, paso):
        n = self.posicion + paso
        if 1 <= n <= len(self.pila):
            self.posicion = n
            self.tarjeta = dict(self.pila[n - 1])
            self.nuevas = 0

    def _rehacer(self, orden, es=None):
        if not self.experto or not self.pila:
            return
        n, carta = self.posicion - 1, dict(self.pila[self.posicion - 1])
        if es is not None:
            carta["es"] = es
        self.pensando = True

        def listo(r, e):
            self.pensando = False
            if e:
                return self.decir("Experto: " + str(explain(e)), "aviso")
            self.pila[n]["es"], self.pila[n]["en"] = r
            if self.posicion == n + 1:
                self.tarjeta = dict(self.pila[n])
        self._en_hilo(lambda: self.experto.rework(carta, orden), listo)

    @Slot(str)
    def rehacer(self, que):
        self._rehacer({"corta": "Más corta: una sola frase con lo esencial.",
                       "amplia": "Más completa: hasta 5 frases, con el contexto disponible."}[que])

    @Slot(str)
    def cambiarEstilo(self, estilo):
        from expert.live import STYLES
        self.estilo = estilo
        if self.experto:
            self.experto.style = estilo
            self._rehacer("Cambia el estilo. " + STYLES[estilo])

    @Slot(str)
    def editar(self, texto):
        if texto.strip():
            self._rehacer("La persona editó answer_es: consérvala tal cual y solo pásala a inglés.", texto.strip())

    @Slot()
    def copiarTarjeta(self):
        QGuiApplication.clipboard().setText(self.tarjeta.get("en", ""))
        self.copiada = True
        QTimer.singleShot(1600, lambda: setattr(self, "copiada", False))

    # ---- Voz autorizada ----
    def _voz(self, texto):
        import voz
        return self.gestor.ejecutar(lambda motor, clave: voz.hablar(texto, motor, clave, self.conectar))

    def _con_voz(self, texto, usar):
        """Sintetiza una vez y reutiliza: escuchar y luego decir no se paga dos veces."""
        guardada = self.sintetizadas.get(texto)
        if guardada is not None:
            return usar(guardada)
        self.enviandoVoz = True

        def listo(r, e):
            self.enviandoVoz = False
            if e:
                return self.decir(str(e) if isinstance(e, Fallo) else "No se pudo preparar la voz", "aviso")
            self.sintetizadas = {texto: r}
            usar(r)
        self._en_hilo(lambda: self.voz(texto), listo)

    sintetizadas = {}

    def _oir(self, muestras):
        if self.sesion:
            self.sesion.escuchar(muestras)

    def _a_la_reunion(self, texto, original):
        def usar(muestras):
            if self.sesion and self.puedeHablar:
                self.sesion.decir(muestras)
                self._linea("Tú, en " + self.otroIdioma, texto, original, True)
        self._con_voz(texto, usar)

    @Slot(bool)
    def oirTarjeta(self, despacio):
        from voz import lento
        self._con_voz(self.tarjeta["en"], lambda m: self._oir(lento(m) if despacio else m))

    @Slot()
    def decirTarjeta(self):
        self._a_la_reunion(self.tarjeta["en"], self.tarjeta["es"])

    @Slot(str)
    def escribir(self, texto):
        experto = self.experto or self.crear_experto(lambda t, d: None)
        self.traduciendoTexto = True

        def listo(r, e):
            self.traduciendoTexto = False
            if e:
                return self.decir(str(explain(e)), "aviso")
            self.revision = {"texto": r, "original": texto}
            self.porEnviar = r
        self._en_hilo(lambda: experto.in_english(texto), listo)

    @Slot()
    def oirRevision(self):
        if self.revision and self.revision.get("mio") and self.sesion:
            voz = self.sesion.retenida
            if voz:
                self._oir(np.concatenate(voz))
        elif self.revision:
            self._con_voz(self.revision["texto"], self._oir)

    @Slot()
    def enviarRevision(self):
        r = self.revision
        if not r or not self.sesion:
            return
        if r.get("mio"):
            self.hablar(False)
            self.sesion.enviar_retenida()
            self._linea("Tú, en " + self.otroIdioma, r["texto"].strip(), "", True)
        else:
            self._a_la_reunion(r["texto"], r["original"])
        self.revision, self.porEnviar = None, ""

    @Slot()
    def descartarRevision(self):
        if self.sesion:
            self.sesion.descartar_retenida()
        self.revision, self.porEnviar = None, ""

    # ---- Señales de vida ----
    def _pulso(self):
        s = self.sesion
        self.nivel = round(min(1.0, max(s.niveles.values()) / 4500), 2) if s and not self.pausada else 0.0
        self.nivelYo = round(min(1.0, s.niveles["yo"] / 4500), 2) if s and self.hablando else 0.0

    def _medir(self):
        if self.sesion:
            r = self.sesion.medidor.resumen()
            nombres = (("texto", "traducción escrita"), ("voz", "voz traducida"), ("experto", "respuesta de Experto"))
            partes = ["%s %s s" % (n, str(r[k]).replace(".", ",")) for k, n in nombres if k in r]
            self.mediciones = "Retraso medido en esta reunión: " + ", ".join(partes) if partes else ""


def montar(puente):
    motor = QQmlApplicationEngine()
    motor.addImageProvider("icono", Iconos())
    c = motor.rootContext()
    c.setContextProperty("puente", puente)
    c.setContextProperty("lineas", puente.lineas)
    motor.load(QUrl.fromLocalFile(str(AQUI / "ventana" / "Principal.qml")))
    motor.load(QUrl.fromLocalFile(str(AQUI / "ventana" / "Preparar.qml")))
    if len(motor.rootObjects()) != 2:
        raise RuntimeError("La pantalla no cargó")
    puente.ventana, puente.preparar = motor.rootObjects()
    return motor


def sin_animaciones():
    if sys.platform != "win32":
        return False
    import ctypes
    valor = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(valor), 0)
    return not valor.value


def aplicacion():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("DeltaX Translator")
    app.setWindowIcon(QIcon(str(AQUI / "icono.png")))
    for letra in (AQUI / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(letra))
    return app


def comprobar_instalacion(llavero, servicios=False):
    """Almacén de claves del sistema y, si se pide, respuesta real de ambos servicios a una clave falsa."""
    faltan = []
    try:
        llavero.set_password("DeltaX comprobacion", "prueba", "valor")
        if llavero.get_password("DeltaX comprobacion", "prueba") != "valor":
            faltan.append("llavero")
        llavero.delete_password("DeltaX comprobacion", "prueba")
    except Exception:
        faltan.append("llavero")
    if servicios:
        for nombre in NOMBRES:
            estado = validar(nombre, "clave-no-valida")[0]
            if estado != "clave":
                faltan.append("%s:%s" % (nombre, estado))
    return faltan


def principal():
    app = aplicacion()
    import keyring
    import sounddevice as sd
    from websockets.asyncio.client import connect

    def lectura(al_bloque, al_perder):
        import pyaudiowpatch
        from lectura import SonidoDelPC
        return [SonidoDelPC(pyaudiowpatch, al_bloque, al_perder)]
    puente = Puente(sd, connect, keyring, lectura if sys.platform == "win32" else None)
    motor = montar(puente)  # noqa: F841 - debe seguir vivo
    if sin_animaciones():
        puente.ritmo = 0.01
        puente.calmaCambio.emit()
    puente.colocar()
    puente.buscarEquipos()
    atajos = Atajos([puente.alternarVisible, lambda: puente.hablar(not puente.hablando)])
    app.installNativeEventFilter(atajos)
    puente.ayudaAtajos = ("Ctrl+Shift+D: mostrar u ocultar. Ctrl+Shift+Espacio: hablar." if len(atajos.activos) == 2
                          else "Otro programa usa los atajos. Recupera la ventana desde el icono junto al reloj.")
    bandeja = QSystemTrayIcon(app.windowIcon(), app)
    menu = QMenu()
    for texto, orden in (("Mostrar u ocultar", puente.alternarVisible), ("Preparación", puente.abrirPreparar),
                         ("Salir", puente.pedirSalir)):
        accion = QAction(texto, menu)
        accion.triggered.connect(orden)
        menu.addAction(accion)
    bandeja.setContextMenu(menu)
    bandeja.activated.connect(lambda r: puente.alternarVisible() if r == QSystemTrayIcon.Trigger else None)
    bandeja.setToolTip("DeltaX Translator")
    bandeja.show()

    def voces():
        from expert.voices import Embedder
        return Embedder(AQUI / "voces.onnx")
    puente._en_hilo(voces, lambda r, e: setattr(puente, "voces", r))
    if puente.hayClave:
        puente.ventana.show()
    else:
        puente.preparar.show()
    if "--comprobar" in sys.argv:
        def informe():
            letras = QFontDatabase.families()
            faltan = [f for f in ("Montserrat", "Inter") if f not in letras]
            faltan += [] if len(atajos.activos) == 2 else ["atajos"]
            faltan += [] if puente.voces else ["voces"]
            faltan += comprobar_instalacion(keyring, bool(os.environ.get("COMPROBAR_SERVICIOS")))
            Path(os.environ["COMPROBACION"]).write_text("ok" if not faltan else "faltan: " + ",".join(faltan))
            app.quit()
        QTimer.singleShot(6000, informe)
    sys.exit(app.exec())


if __name__ == "__main__":
    principal()
