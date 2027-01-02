"""Modo lectura, sin cables virtuales: oye lo que suena en el computador (Windows)."""
import queue
import threading
import time

import numpy as np

RATE, BLOQUE = 24000, 2400


def a_24k(crudo, canales, origen):
    x = np.frombuffer(crudo, np.int16).astype(np.float32)
    x = x[:len(x) // canales * canales].reshape(-1, canales).mean(axis=1)
    if origen == RATE or not len(x):
        return x.astype(np.int16)
    if origen % RATE == 0:
        k = origen // RATE
        return x[:len(x) // k * k].reshape(-1, k).mean(axis=1).astype(np.int16)
    n = round(len(x) * RATE / origen)
    return np.interp(np.arange(n) * origen / RATE, np.arange(len(x)), x).astype(np.int16)


class SonidoDelPC:
    def __init__(self, modulo, al_bloque, al_perder, pa=None):
        self.pa = pa or modulo.PyAudio()
        equipo = self.pa.get_default_wasapi_loopback()
        self.canales, self.origen = int(equipo["maxInputChannels"]), int(equipo["defaultSampleRate"])
        self.cola, self.corre = queue.Queue(), True
        self.al_bloque, self.al_perder = al_bloque, al_perder

        def llega(datos, n, tiempo, estado):
            self.cola.put(datos)
            return None, modulo.paContinue
        self.flujo = self.pa.open(format=modulo.paInt16, channels=self.canales, rate=self.origen, input=True,
                                  input_device_index=equipo["index"], frames_per_buffer=self.origen // 50,
                                  stream_callback=llega)
        self.hilo = threading.Thread(target=self._leer, daemon=True)
        self.hilo.start()

    def _leer(self):
        resto, ultimo = np.zeros(0, np.int16), time.monotonic()
        while self.corre:
            try:
                resto = np.concatenate([resto, a_24k(self.cola.get(timeout=0.1), self.canales, self.origen)])
                ultimo = time.monotonic()
            except queue.Empty:
                if time.monotonic() - ultimo > 0.2:  # Windows no manda nada mientras no suena nada
                    resto = np.concatenate([resto, np.zeros(BLOQUE, np.int16)])
                try:
                    vivo = self.flujo.is_active()
                except OSError:
                    vivo = False
                if not vivo and self.corre:
                    self.al_perder("sonido")
                    return
            while len(resto) >= BLOQUE:
                self.al_bloque(resto[:BLOQUE])
                resto = resto[BLOQUE:]

    def close(self):
        self.corre = False
        self.hilo.join(2)
        try:
            self.flujo.stop_stream()
            self.flujo.close()
            self.pa.terminate()
        except OSError:
            pass
