"""Mezcla de voz original y traducción para una salida de audio (int16 mono, 24 kHz)."""
import threading

import numpy as np

RATE = 24000
UMBRAL = 250          # nivel desde el que se considera que hay voz
SIN_TRADUCCION = 3.0  # segundos hablados sin traducción: ya está en el idioma correcto
MAX_ORIGINAL = RATE * 4 // 10
MAX_TRADUCCION = RATE * 30


def nivel(muestras):
    if not len(muestras):
        return 0.0
    return float(np.sqrt(np.mean(np.square(muestras.astype(np.float32)))))


class Buffer:
    """Cola de audio con un pequeño colchón para que la red o el equipo no la entrecorten."""

    def __init__(self, maximo, colchon=RATE * 12 // 100):
        self.maximo, self.colchon = maximo, colchon
        self.datos, self.sonando, self.esperado = np.zeros(0, np.int16), False, 0

    def poner(self, muestras):
        self.datos = np.concatenate([self.datos, muestras])
        if len(self.datos) > self.maximo:  # atraso acumulado: vuelve al colchón
            self.datos = self.datos[-max(self.colchon, len(muestras)):]

    def sacar(self, n):
        if not self.sonando and len(self.datos):
            self.esperado += n
            self.sonando = len(self.datos) >= self.colchon or self.esperado >= 2 * self.colchon
        if not self.sonando:
            return np.zeros(n, np.int16)
        trozo, self.datos = self.datos[:n], self.datos[n:]
        if not len(self.datos):
            self.sonando, self.esperado = False, 0
        return np.pad(trozo, (0, n - len(trozo)))


class Mezcla:
    """La voz original pasa entera si no hace falta traducir y baja si hay traducción.

    `baja` es el volumen de la voz original mientras se traduce.
    """

    def __init__(self, baja=0.15, traduciendo=False):
        self.baja = baja
        self.traduciendo = traduciendo
        self.hablado = 0.0
        self.ganancia = baja if traduciendo else 1.0
        self.original = Buffer(MAX_ORIGINAL)
        self.voces = {}
        self.cerrojo = threading.Lock()

    def poner_original(self, muestras):
        with self.cerrojo:
            self.original.poner(muestras)
            if nivel(muestras) > UMBRAL:
                self.hablado += len(muestras) / RATE
                if self.hablado >= SIN_TRADUCCION:
                    self.traduciendo = False

    def poner_traduccion(self, muestras, voz="principal", decide=True):
        """`decide=False`: voz ajena al original de esta salida; no cambia su volumen."""
        with self.cerrojo:
            self.voces.setdefault(voz, Buffer(MAX_TRADUCCION)).poner(muestras)
            if decide and nivel(muestras) > UMBRAL:
                self.traduciendo, self.hablado = True, 0.0

    def sacar(self, n):
        with self.cerrojo:
            meta = self.baja if self.traduciendo else 1.0
            rampa = np.linspace(self.ganancia, meta, n, dtype=np.float32)
            self.ganancia = meta
            suma = self.original.sacar(n).astype(np.float32) * rampa
            for buffer in self.voces.values():
                suma += buffer.sacar(n)
            return np.clip(suma, -32768, 32767).astype(np.int16)

    def pendiente(self):
        with self.cerrojo:
            return max((len(b.datos) for b in self.voces.values()), default=0) / RATE
