"""Une micrófono, Meet, audífonos y los canales de traducción."""
import asyncio
import threading
import time

import numpy as np

from interprete import MOTORES, Canal, ErrorDefinitivo
from mezcla import RATE, Mezcla, nivel

BLOQUE = RATE // 10


class Reunion:
    def __init__(self, sd, conectar, motor, clave, microfono, audifonos, hacia_meet, desde_meet,
                 al_texto, al_estado, al_terminar, para_todos=False):
        self.sd, self.conectar, self.motor, self.clave = sd, conectar, MOTORES[motor], clave
        self.ids = dict(microfono=microfono, audifonos=audifonos, hacia=hacia_meet, desde=desde_meet)
        self.al_texto, self.al_estado, self.al_terminar = al_texto, al_estado, al_terminar
        self.a_meet = Mezcla(baja=0.15, traduciendo=True)  # tú hablas español casi siempre
        self.a_mi = Mezcla(baja=0.15)
        self.para_todos = para_todos
        self.niveles = {"yo": 0.0, "reunion": 0.0}
        self.estados = {}
        self.bucle = self.fin = self.hilo = None
        self.pedido = threading.Event()

    def iniciar(self):
        self.hilo = threading.Thread(target=self._trabajar, daemon=True)
        self.hilo.start()

    def detener(self):
        self.pedido.set()
        if self.bucle and self.fin:
            try:
                self.bucle.call_soon_threadsafe(self.fin.set)
            except RuntimeError:
                pass

    def _trabajar(self):
        motivo = ""
        try:
            asyncio.run(self._correr())
        except ErrorDefinitivo as error:
            motivo = str(error)
        except self.sd.PortAudioError:
            motivo = "No se pudo usar un equipo de audio. Revisa que esté conectado y vuelve a iniciar."
        except Exception as error:
            motivo = "La reunión se detuvo por un error: " + type(error).__name__
        self.al_terminar(motivo)

    def _estado(self, nombre):
        def cambiar(valor):
            self.estados[nombre] = valor
            self.al_estado("reconectando" if "reconectando" in self.estados.values() else "activo")
        return cambiar

    def _abrir(self, clase, equipo, funcion):
        extra = self.sd.WasapiSettings(auto_convert=True) if hasattr(self.sd, "WasapiSettings") else None
        return clase(device=equipo, samplerate=RATE, channels=1, dtype="int16",
                     blocksize=BLOQUE if clase is self.sd.InputStream else RATE // 50, callback=funcion, extra_settings=extra)

    async def _correr(self):
        self.bucle, self.fin = asyncio.get_running_loop(), asyncio.Event()
        if self.pedido.is_set():
            return

        def muestras(pcm):
            return np.frombuffer(pcm, np.int16)

        def yo_en_ingles(pcm):
            self.a_meet.poner_traduccion(muestras(pcm))

        def ellos_en_espanol(pcm):
            self.a_mi.poner_traduccion(muestras(pcm))
            if self.para_todos:
                self.a_meet.poner_traduccion(muestras(pcm), "espanol", decide=False)

        def ellos_en_ingles(pcm):
            if self.para_todos:
                self.a_meet.poner_traduccion(muestras(pcm), "ingles", decide=False)

        def canal(nombre, idioma, audio, texto):
            return Canal(self.motor(idioma, self.clave), self.conectar, audio, texto, self._estado(nombre))

        yo = canal("yo", "en", yo_en_ingles, lambda t: self.al_texto("yo", t))
        ellos = canal("ellos", "es", ellos_en_espanol, lambda t: self.al_texto("reunion", t))

        def leer(quien, mezcla, repartir):
            def funcion(datos, n, tiempo, estado):
                bloque = np.array(datos[:, 0], np.int16)
                self.niveles[quien] = nivel(bloque)
                mezcla.poner_original(bloque)
                try:
                    self.bucle.call_soon_threadsafe(repartir, bloque.tobytes())
                except RuntimeError:
                    pass
            return funcion

        def escribir(mezcla):
            def funcion(datos, n, tiempo, estado):
                datos[:, 0] = mezcla.sacar(n)
            return funcion

        extra = {}  # canal de inglés para todos: existe solo mientras se usa

        def repartir_reunion(pcm):
            ellos.enviar(pcm)
            if "canal" in extra:
                extra["canal"].enviar(pcm)

        sd = self.sd
        flujos = []
        tareas = {asyncio.create_task(yo.ejecutar()), asyncio.create_task(ellos.ejecutar())}
        cerrando = set()
        try:
            for clase, equipo, funcion in (
                    (sd.OutputStream, self.ids["audifonos"], escribir(self.a_mi)),
                    (sd.OutputStream, self.ids["hacia"], escribir(self.a_meet)),
                    (sd.InputStream, self.ids["microfono"], leer("yo", self.a_meet, yo.enviar)),
                    (sd.InputStream, self.ids["desde"], leer("reunion", self.a_mi, repartir_reunion))):
                flujo = self._abrir(clase, equipo, funcion)
                flujos.append(flujo)
                flujo.start()
            while not self.fin.is_set():
                if self.para_todos and "canal" not in extra:
                    extra["canal"] = canal("todos", "en", ellos_en_ingles, lambda t: self.al_texto("todos", t))
                    tarea = asyncio.create_task(extra["canal"].ejecutar())
                    extra["tarea"] = tarea
                    tareas.add(tarea)
                elif not self.para_todos and "canal" in extra:
                    extra.pop("canal").detener()
                    tarea = extra.pop("tarea")
                    tareas.discard(tarea)
                    cerrando.add(tarea)
                    self.estados.pop("todos", None)
                for tarea in tareas:
                    if tarea.done():
                        tarea.result()  # lanza el error definitivo
                for flujo in flujos:
                    if not flujo.active:
                        raise sd.PortAudioError("Equipo desconectado")
                try:
                    await asyncio.wait_for(self.fin.wait(), 0.25)
                except asyncio.TimeoutError:
                    pass
            # Última frase: se deja de escuchar, se espera la traducción y se reproduce.
            self.al_estado("terminando")
            for flujo in flujos[2:]:
                flujo.stop()
            yo.detener()
            ellos.detener()
            if "canal" in extra:
                extra["canal"].detener()
            await asyncio.gather(*tareas, return_exceptions=True)
            limite = time.monotonic() + 15
            while max(self.a_meet.pendiente(), self.a_mi.pendiente()) > 0 and time.monotonic() < limite:
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.2)
        finally:
            for tarea in tareas | cerrando:
                tarea.cancel()
            await asyncio.gather(*tareas, *cerrando, return_exceptions=True)
            for flujo in flujos:
                flujo.close()


def probar(sd, equipos):
    """Suena un tono en los audífonos y comprueba que cada cable lleva el sonido."""
    t = np.arange(int(RATE * 0.6)) / RATE
    tono = (np.sin(2 * np.pi * 660 * t) * 6000).astype(np.int16).reshape(-1, 1)
    ajuste = sd.WasapiSettings(auto_convert=True) if hasattr(sd, "WasapiSettings") else None
    sd.play(tono, RATE, device=equipos["audifonos"], blocking=True, extra_settings=ajuste)
    fallas = []
    for nombre, salida, entrada in (("micrófono de Meet", equipos["hacia"], equipos["hacia_lee"]),
                                    ("altavoz de Meet", equipos["desde_escribe"], equipos["desde"])):
        try:
            oido = sd.playrec(tono, RATE, channels=1, dtype="int16", device=(entrada, salida), blocking=True,
                              extra_settings=(ajuste, ajuste))
            if nivel(oido[:, 0]) < 300:
                fallas.append(nombre)
        except sd.PortAudioError:
            fallas.append(nombre)
    voz = sd.rec(int(RATE * 1.5), RATE, channels=1, dtype="int16", device=equipos["microfono"], blocking=True,
                 extra_settings=ajuste)
    return fallas, nivel(voz[:, 0]) > 60
