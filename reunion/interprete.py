"""Un canal de traducción de voz continuo hacia un idioma, con Google u OpenAI.

Abre una sesión nueva antes del límite del servicio (buscando una pausa), se
reconecta si cae la red y al detenerse espera la última frase.
"""
import asyncio
import base64
import json
from collections import deque

import numpy as np

from proveedores import Fallo

RATE = 24000
QUEUE_BLOCKS = 100  # 10 s de audio en bloques de 100 ms
SILENCIO = 250


class ErrorDefinitivo(Exception):
    """Reintentar no lo arregla: clave rechazada o cuenta sin saldo."""

    def __init__(self, mensaje, tipo="clave"):
        super().__init__(mensaje)
        self.tipo = tipo


class Inaccesible(ErrorDefinitivo):
    """Varios intentos seguidos sin conectar: conviene probar con el proveedor secundario."""


class OpenAI:
    nombre = "OpenAI"
    renovar, limite, drenar, callado = 50 * 60, 55 * 60, 12, None

    def __init__(self, idioma, clave):
        self.idioma, self.clave = idioma, clave

    def direccion(self):
        return ("wss://api.openai.com/v1/realtime/translations?model=gpt-realtime-translate",
                {"Authorization": "Bearer " + self.clave})

    def inicio(self):
        return {"type": "session.update", "session": {"audio": {"output": {"language": self.idioma}}}}

    def audio(self, pcm):
        return {"type": "session.input_audio_buffer.append", "audio": base64.b64encode(pcm).decode()}

    def cierre(self):
        return {"type": "session.close"}

    def leer(self, evento):
        tipo = evento.get("type")
        if tipo == "error":
            error = evento.get("error") or {}
            codigo = error.get("code") or error.get("type")
            if codigo == "invalid_api_key":
                raise ErrorDefinitivo("La clave de OpenAI no es válida.")
            if codigo == "insufficient_quota":
                raise ErrorDefinitivo("La cuenta de OpenAI no tiene saldo.", "cuota")
            raise ConnectionError("error del servicio")
        if tipo == "session.updated":
            yield "listo", None
        elif tipo == "session.output_audio.delta":
            yield "audio", base64.b64decode(evento["delta"])
        elif tipo == "session.output_transcript.delta":
            yield "texto", evento["delta"]
        elif tipo == "session.closed":
            yield "fin", None

    def rechazo(self, codigo, motivo):
        return False


class A16k:
    """Convierte 24 kHz a 16 kHz sin cortes entre bloques."""

    def __init__(self):
        n = np.arange(-24, 25)
        filtro = np.sinc(n / 3) * np.hamming(len(n))  # corta en 8 kHz sobre 48 kHz
        self.filtro = 2 * filtro / filtro.sum()
        self.previo = np.zeros(len(n) - 1)
        self.fase = 0

    def __call__(self, pcm):
        doble = np.zeros(len(pcm))  # 2 bytes por muestra: el doble de muestras
        doble[::2] = np.frombuffer(pcm, np.int16)
        todo = np.concatenate([self.previo, doble])
        self.previo = todo[-(len(self.filtro) - 1):]
        limpio = np.convolve(todo, self.filtro, "valid")
        salida = limpio[self.fase::3]
        self.fase = (self.fase - len(limpio)) % 3
        return np.clip(salida, -32768, 32767).astype(np.int16).tobytes()


class Google:
    nombre = "Google"
    renovar, limite, drenar, callado = 450, 540, 12, 2.5  # la conexión dura unos 10 minutos

    def __init__(self, idioma, clave):
        self.idioma, self.clave = idioma, clave
        self.reducir = A16k()
        self.variante = 0

    def direccion(self):
        return ("wss://generativelanguage.googleapis.com/ws/"
                "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent",
                {"x-goog-api-key": self.clave})

    def inicio(self):
        generar = {"responseModalities": ["AUDIO"], "translationConfig": {
            "targetLanguageCode": self.idioma, "echoTargetLanguage": False}}
        setup = {"model": "models/gemini-4-live-translate", "generationConfig": generar}
        # Las guías ubican la transcripción en dos lugares distintos; si una es rechazada se usa la otra.
        if self.variante == 0:
            generar["outputAudioTranscription"] = {}
        elif self.variante == 1:
            setup["outputAudioTranscription"] = {}
        return {"setup": setup}

    def audio(self, pcm):
        return {"realtimeInput": {"audio": {"data": base64.b64encode(self.reducir(pcm)).decode(),
                                             "mimeType": "audio/pcm;rate=16000"}}}

    def cierre(self):
        return {"realtimeInput": {"audioStreamEnd": True}}

    def leer(self, evento):
        if "setupComplete" in evento:
            yield "listo", None
        if "goAway" in evento:
            yield "renovar", None
        contenido = evento.get("serverContent") or {}
        for parte in (contenido.get("modelTurn") or {}).get("parts", []):
            datos = (parte.get("inlineData") or {}).get("data")
            if datos:
                yield "audio", base64.b64decode(datos)
        texto = (contenido.get("outputTranscription") or {}).get("text")
        if texto:
            yield "texto", texto

    def rechazo(self, codigo, motivo):
        """True si vale la pena reintentar en el acto con otra forma de configuración."""
        bajo = motivo.lower()
        if "api key" in bajo or "api_key" in bajo:
            raise ErrorDefinitivo("La clave de Google no es válida.")
        if "quota" in bajo or "billing" in bajo:
            raise ErrorDefinitivo("La cuenta de Google llegó a su límite de uso o no tiene saldo.", "cuota")
        if codigo == 1007 and self.variante < 2:
            self.variante += 1
            return True
        return False


MOTORES = {"Google": Google, "OpenAI": OpenAI}


class Canal:
    def __init__(self, motor, conectar, al_audio, al_texto, al_estado, espera=1.0, maximo=None):
        self.maximo = maximo  # intentos fallidos seguidos antes de rendirse; None: reintenta siempre
        self.fallidos, self.cuota = 0, False
        self.motor, self.conectar, self.espera = motor, conectar, espera
        self.al_audio, self.al_texto, self.al_estado = al_audio, al_texto, al_estado
        self.cola = deque(maxlen=QUEUE_BLOCKS)  # si la red se atasca, cae lo más viejo
        self.hay, self.fin = asyncio.Event(), asyncio.Event()
        self.pausa = 0
        self.cerrando = None  # sesión anterior que aún termina de hablar

    def pendiente(self):
        return list(self.cola)

    def enviar(self, pcm):
        """Se llama desde el mismo bucle asyncio."""
        fuerte = np.abs(np.frombuffer(pcm, np.int16).astype(np.int32)).mean() > SILENCIO
        self.pausa = 0 if fuerte else self.pausa + 1
        self.cola.append(pcm)
        self.hay.set()

    def detener(self):
        self.fin.set()
        self.hay.set()

    async def _abrir(self):
        direccion, cabeceras = self.motor.direccion()
        ws = await asyncio.wait_for(self.conectar(direccion, additional_headers=cabeceras), 15)
        try:
            await ws.send(json.dumps(self.motor.inicio()))
            while True:
                evento = json.loads(await asyncio.wait_for(ws.recv(), 15))
                if any(tipo == "listo" for tipo, _ in self.motor.leer(evento)):
                    return ws
        except BaseException:
            await ws.close()
            raise

    async def _recibir(self, ws, sesion):
        reloj = asyncio.get_running_loop().time
        async for crudo in ws:
            for tipo, dato in self.motor.leer(json.loads(crudo)):
                if tipo in ("audio", "texto"):
                    sesion["ultimo"] = reloj()
                    if self.cerrando is not None and self.cerrando is not sesion:
                        sesion["espera"].append((tipo, dato))  # primero termina la frase anterior
                    else:
                        self._entregar(tipo, dato)
                elif tipo == "renovar":
                    sesion["renovar"] = True
                elif tipo == "fin":
                    return
        raise ConnectionError("conexión cerrada")

    def _entregar(self, tipo, dato):
        (self.al_audio if tipo == "audio" else self.al_texto)(dato)

    async def _mandar(self, ws, sesion):
        """Envía audio hasta que toque renovar (True) o detener (False)."""
        reloj = asyncio.get_running_loop().time
        inicio = reloj()
        while True:
            while self.cola:
                await ws.send(json.dumps(self.motor.audio(self.cola.popleft())))
            if self.fin.is_set():
                return False
            pasado = reloj() - inicio
            if (sesion["renovar"] or pasado >= self.motor.limite
                    or (pasado >= self.motor.renovar and self.pausa >= 6)):
                return True
            self.hay.clear()
            try:
                await asyncio.wait_for(self.hay.wait(), 0.5)
            except asyncio.TimeoutError:
                pass

    async def _cerrar(self, ws, receptor, sesion):
        """Deja que el servicio entregue lo que falta y luego cierra."""
        reloj = asyncio.get_running_loop().time
        inicio = sesion["ultimo"] = reloj()
        try:
            await ws.send(json.dumps(self.motor.cierre()))
            while not receptor.done() and reloj() - inicio < self.motor.drenar:
                if self.motor.callado and reloj() - sesion["ultimo"] > self.motor.callado:
                    break
                await asyncio.wait({receptor}, timeout=0.1)
        except Exception:
            pass
        finally:
            receptor.cancel()
            await asyncio.gather(receptor, return_exceptions=True)
            await ws.close()

    def _soltar(self, sesion):
        espera, sesion["espera"] = sesion["espera"], []
        for tipo, dato in espera:
            self._entregar(tipo, dato)

    async def ejecutar(self):
        intentos, cierre, sesion = 0, None, None
        try:
            while not self.fin.is_set():
                ws = receptor = None
                try:
                    ws = await self._abrir()
                    self.fallidos, self.cuota = 0, False
                    self.al_estado("activo")
                    sesion = {"renovar": False, "ultimo": 0.0, "espera": []}
                    receptor = asyncio.create_task(self._recibir(ws, sesion))
                    emisor = asyncio.create_task(self._mandar(ws, sesion))
                    try:
                        pendientes = {receptor, emisor} | ({cierre} if cierre else set())
                        while not (receptor.done() or emisor.done()):
                            await asyncio.wait(pendientes, return_when=asyncio.FIRST_COMPLETED)
                            if cierre and cierre.done():
                                pendientes.discard(cierre)
                                cierre = self.cerrando = None
                                self._soltar(sesion)
                                intentos = 0
                        if not emisor.done():
                            receptor.result()  # lanza el motivo de la caída
                            raise ConnectionError("sesión cerrada")
                        emisor.result()
                        intentos = 0
                    finally:
                        emisor.cancel()
                        await asyncio.gather(emisor, return_exceptions=True)
                    if cierre:
                        await cierre
                        self._soltar(sesion)
                    self.cerrando = sesion
                    cierre = asyncio.create_task(self._cerrar(ws, receptor, sesion))
                    ws = receptor = None
                except ErrorDefinitivo:
                    raise
                except Exception as error:
                    http = getattr(getattr(error, "response", None), "status_code", None)
                    if http == 401:
                        raise ErrorDefinitivo("La clave de " + self.motor.nombre + " no es válida.") from error
                    if http == 403:
                        raise ErrorDefinitivo("Tu cuenta de " + self.motor.nombre
                                              + " no tiene acceso a la traducción de voz.", "acceso") from error
                    marco = getattr(error, "rcvd", None)
                    if marco is not None and self.motor.rechazo(marco.code, marco.reason or ""):
                        continue
                    if self.fin.is_set():
                        break
                    self.fallidos += 1
                    self.cuota = self.cuota or http == 429
                    if self.maximo and (self.fallidos >= self.maximo or http == 429):
                        tipo = "cuota" if self.cuota else "servicio" if http and http >= 500 else "conexion"
                        raise Inaccesible("No se pudo conectar con " + self.motor.nombre + ".", tipo) from error
                    self.al_estado("reconectando")
                    pausa = min(self.espera * 2 ** intentos, 15)
                    intentos = min(intentos + 1, 6)
                    try:
                        await asyncio.wait_for(self.fin.wait(), pausa)
                    except asyncio.TimeoutError:
                        pass
                finally:
                    if receptor is not None:
                        receptor.cancel()
                        await asyncio.gather(receptor, return_exceptions=True)
                        self._soltar(sesion)
                    if ws is not None:
                        await ws.close()
            if cierre:
                await cierre
        finally:
            self.cerrando = None
            if cierre and not cierre.done():
                cierre.cancel()
                await asyncio.gather(cierre, return_exceptions=True)


class Relevo:
    """Un canal que pasa al proveedor secundario cuando el que está en uso falla.

    `crear(proveedor, maximo)` arma el Canal; los dos sentidos comparten el `gestor`.
    """

    def __init__(self, gestor, crear, avisar=lambda proveedor: None):
        self.gestor, self.crear, self.avisar = gestor, crear, avisar
        self.fin = False
        self.usados = []
        self.proveedor = gestor.activo
        self.canal = self._nuevo()

    def _nuevo(self):
        quedan = [p for p in self.gestor.orden() if p not in self.usados and p != self.proveedor]
        return self.crear(self.proveedor, 3 if quedan else None)

    def enviar(self, pcm):
        self.canal.enviar(pcm)

    def detener(self):
        self.fin = True
        self.canal.detener()

    async def ejecutar(self):
        while True:
            try:
                return await self.canal.ejecutar()
            except ErrorDefinitivo as error:
                siguiente = self.gestor.fallo(Fallo(error.tipo, self.proveedor))
                self.usados.append(self.proveedor)
                if self.fin or not siguiente or siguiente in self.usados:
                    raise
                pendiente = self.canal.pendiente()
                self.proveedor = siguiente
                self.canal = self._nuevo()
                for bloque in pendiente:
                    self.canal.enviar(bloque)
                self.avisar(siguiente)
