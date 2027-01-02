"""Una reunión en curso: audio, traducción en ambos sentidos y voz que sale solo con permiso.

Con dos cables virtuales oyes la traducción y puedes hablar en la reunión. Sin cables
funciona en modo lectura: escucha el sonido del computador y solo muestra texto.
"""
import asyncio
import statistics
import threading
import time

import numpy as np

from interprete import MOTORES, Canal, ErrorDefinitivo, Relevo
from mezcla import RATE, UMBRAL, Mezcla, nivel

BLOQUE = RATE // 10
COLA_AL_CERRAR = 12  # 1,2 s de silencio para que el servicio cierre la frase


class Medidor:
    """Tiempos reales de esta reunión, sin guardar lo que se dijo."""

    def __init__(self):
        self.tiempos = {"texto": [], "voz": [], "experto": []}
        self.silencio, self.espera = 10, {}

    def oir(self, fuerte):
        if fuerte and self.silencio >= 8:
            ahora = time.monotonic()
            self.espera = {"texto": ahora, "voz": ahora}
        self.silencio = 0 if fuerte else self.silencio + 1

    def llego(self, que, desde=None):
        inicio = desde if desde is not None else self.espera.pop(que, None)
        if inicio is not None:
            self.tiempos[que].append(time.monotonic() - inicio)

    def resumen(self):
        return {k: round(statistics.median(v), 1) for k, v in self.tiempos.items() if v}


class Sesion:
    def __init__(self, conectar, motor, clave, equipos, avisar, sd=None, lectura=None, mio="es", otro="en",
                 gestor=None):
        """`avisar(tipo, dato)` llega desde otros hilos. `lectura(al_bloque, al_perder)` abre el sonido del PC."""
        self.sd, self.conectar, self.clave = sd, conectar, clave
        self.gestor = gestor
        self.motor, self.equipos, self.avisar, self.lectura = MOTORES[motor], equipos, avisar, lectura
        self.mio, self.otro = mio, otro
        self.a_meet = Mezcla(baja=0.0, traduciendo=True)
        self.a_mi = Mezcla(baja=0.15)
        self.niveles = {"yo": 0.0, "reunion": 0.0}
        self.medidor = Medidor()
        self.oyente = None          # Experto: recibe (quien, muestras a 24 kHz)
        self.para_todos = self.revisar = self.abierto = self.pausada = False
        self.cola_silencio = 0
        self.retenida = []          # voz traducida que espera permiso
        self.permiso = "retener"    # retener, pasar o tirar lo que aún llega de la última frase
        self.sordo_hasta = 0.0      # modo lectura: no oírse a sí misma
        self.estados, self.bucle, self.fin = {}, None, None
        self.pedido = threading.Event()

    # Órdenes desde la pantalla
    def iniciar(self):
        threading.Thread(target=self._trabajar, daemon=True).start()

    def detener(self):
        self.pedido.set()
        if self.bucle and self.fin:
            try:
                self.bucle.call_soon_threadsafe(self.fin.set)
            except RuntimeError:
                pass

    def hablar(self, si):
        """Abre o cierra tu micrófono hacia la traducción."""
        if si:
            self.retenida, self.permiso = [], "retener"
        elif self.abierto:
            self.cola_silencio = COLA_AL_CERRAR
        self.abierto = si

    def enviar_retenida(self):
        self.permiso = "pasar"
        voz, self.retenida = self.retenida, []
        for trozo in voz:
            self.a_meet.poner_traduccion(trozo, "autorizada", decide=False)

    def descartar_retenida(self):
        self.retenida, self.permiso = [], "tirar"

    def espera_permiso(self):
        return self.revisar and self.permiso != "pasar"

    def decir(self, muestras):
        """Voz autorizada por la persona, hacia la reunión."""
        self.a_meet.poner_traduccion(muestras, "autorizada", decide=False)

    def escuchar(self, muestras):
        """Pronunciación, solo en los audífonos."""
        if self.lectura:
            self.sordo_hasta = time.monotonic() + len(muestras) / RATE + 0.6
            self.sd.play(muestras, RATE, device=self.equipos.get("audifonos"))
        else:
            self.a_mi.poner_traduccion(muestras, "pronunciacion", decide=False)

    # Trabajo
    def _trabajar(self):
        motivo = ""
        try:
            asyncio.run(self._correr())
        except ErrorDefinitivo as error:
            motivo = str(error)
        except OSError:
            motivo = "No se pudo usar un equipo de audio. Revisa que esté conectado."
        except Exception as error:
            es_audio = self.sd is not None and isinstance(error, self.sd.PortAudioError)
            motivo = ("No se pudo usar un equipo de audio. Revisa que esté conectado." if es_audio
                      else "La reunión se detuvo por un error: " + type(error).__name__)
        self.avisar("fin", motivo)

    def _estado(self, nombre):
        def cambiar(valor):
            self.estados[nombre] = valor
            self.avisar("estado", "reconectando" if "reconectando" in self.estados.values() else "activo")
        return cambiar

    def _abrir(self, clase, equipo, funcion):
        extra = self.sd.WasapiSettings(auto_convert=True) if hasattr(self.sd, "WasapiSettings") else None
        return clase(device=equipo, samplerate=RATE, channels=1, dtype="int16",
                     blocksize=BLOQUE if clase is self.sd.InputStream else RATE // 50,
                     callback=funcion, extra_settings=extra)

    async def _correr(self):
        self.bucle, self.fin = asyncio.get_running_loop(), asyncio.Event()
        if self.pedido.is_set():
            return

        def a_muestras(pcm):
            return np.frombuffer(pcm, np.int16)

        def mi_voz(pcm):
            voz = a_muestras(pcm)
            if self.espera_permiso():
                if self.permiso == "retener":
                    self.retenida.append(voz)
            else:
                self.a_meet.poner_traduccion(voz)

        def su_voz(pcm):
            voz = a_muestras(pcm)
            if nivel(voz) > UMBRAL:
                self.medidor.llego("voz")
            if not self.lectura:
                self.a_mi.poner_traduccion(voz)
            if self.para_todos:
                self.a_meet.poner_traduccion(voz, "para_mi_idioma", decide=False)

        def su_voz_en_otro(pcm):
            if self.para_todos:
                self.a_meet.poner_traduccion(a_muestras(pcm), "para_otro_idioma", decide=False)

        def su_texto(t):
            self.medidor.llego("texto")
            self.avisar("texto", ("reunion", t))

        def canal(nombre, idioma, audio, texto):
            if self.gestor is None:
                return Canal(self.motor(idioma, self.clave), self.conectar, audio, texto, self._estado(nombre))
            relevo, estado = None, self._estado(nombre)

            def cambiar(valor):
                if relevo and valor == "activo":
                    self.gestor.funciona(relevo.proveedor)
                estado(valor)

            def crear(proveedor, maximo):
                motor = MOTORES[proveedor](idioma, self.gestor.clave(proveedor))
                return Canal(motor, self.conectar, audio, texto, cambiar, maximo=maximo)
            relevo = Relevo(self.gestor, crear, lambda p: self.avisar("proveedor", p))
            return relevo

        def al_bucle(funcion, dato):
            try:
                self.bucle.call_soon_threadsafe(funcion, dato)
            except RuntimeError:
                pass

        ellos = canal("ellos", self.mio, su_voz, su_texto)
        tareas = {asyncio.create_task(ellos.ejecutar())}
        yo, extra, cerrando, flujos, capturas = None, {}, set(), [], []

        def repartir_reunion(pcm):
            ellos.enviar(pcm)
            if "canal" in extra:
                extra["canal"].enviar(pcm)

        def llega_reunion(bloque):
            if self.pausada or time.monotonic() < self.sordo_hasta:
                bloque = np.zeros_like(bloque)
            self.niveles["reunion"] = fuerza = nivel(bloque)
            self.medidor.oir(fuerza > UMBRAL)
            self.a_mi.poner_original(bloque)
            if self.oyente:
                self.oyente("Reunión", bloque)
            al_bucle(repartir_reunion, bloque.tobytes())

        def leer_reunion(datos, n, tiempo, estado):
            llega_reunion(np.array(datos[:, 0], np.int16))

        def leer_yo(datos, n, tiempo, estado):
            bloque = np.array(datos[:, 0], np.int16)
            self.niveles["yo"] = nivel(bloque)
            if self.oyente and not self.pausada:
                self.oyente("Yo", bloque)
            if self.abierto:
                al_bucle(yo.enviar, bloque.tobytes())
            elif self.cola_silencio:
                self.cola_silencio -= 1
                al_bucle(yo.enviar, bytes(bloque.nbytes))

        def escribir(mezcla):
            def funcion(datos, n, tiempo, estado):
                datos[:, 0] = mezcla.sacar(n)
            return funcion

        perdido = []
        try:
            if self.lectura:
                capturas = self.lectura(llega_reunion, perdido.append)
            else:
                yo = canal("yo", self.otro, mi_voz, lambda t: self.avisar("texto", ("yo", t)))
                tareas.add(asyncio.create_task(yo.ejecutar()))
                sd, e = self.sd, self.equipos
                for clase, equipo, funcion in ((sd.OutputStream, e["audifonos"], escribir(self.a_mi)),
                                               (sd.OutputStream, e["hacia"], escribir(self.a_meet)),
                                               (sd.InputStream, e["microfono"], leer_yo),
                                               (sd.InputStream, e["desde"], leer_reunion)):
                    flujo = self._abrir(clase, equipo, funcion)
                    flujos.append(flujo)
                    flujo.start()
            while not self.fin.is_set():
                if self.para_todos and yo and "canal" not in extra:
                    extra["canal"] = canal("todos", self.otro, su_voz_en_otro, lambda t: None)
                    extra["tarea"] = asyncio.create_task(extra["canal"].ejecutar())
                    tareas.add(extra["tarea"])
                elif not self.para_todos and "canal" in extra:
                    extra.pop("canal").detener()
                    tarea = extra.pop("tarea")
                    tareas.discard(tarea)
                    cerrando.add(tarea)
                    self.estados.pop("todos", None)
                for tarea in tareas:
                    if tarea.done():
                        tarea.result()
                if perdido or any(not f.active for f in flujos):
                    raise OSError("equipo desconectado")
                try:
                    await asyncio.wait_for(self.fin.wait(), 0.25)
                except asyncio.TimeoutError:
                    pass
            self.avisar("estado", "terminando")
            for flujo in flujos[2:]:
                flujo.stop()
            ellos.detener()
            if yo:
                yo.detener()
            if "canal" in extra:
                extra["canal"].detener()
            await asyncio.gather(*tareas, return_exceptions=True)
            limite = time.monotonic() + 15
            while flujos and max(self.a_meet.pendiente(), self.a_mi.pendiente()) > 0 and time.monotonic() < limite:
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.2)
        finally:
            for tarea in tareas | cerrando:
                tarea.cancel()
            await asyncio.gather(*tareas, *cerrando, return_exceptions=True)
            for flujo in flujos:
                flujo.close()
            for captura in capturas:
                captura.close()
