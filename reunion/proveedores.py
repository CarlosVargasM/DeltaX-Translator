"""Claves, proveedor principal y secundario, validación y cambio automático. Sin pantalla."""
import json
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

NOMBRES = ("Google", "OpenAI")
CAMBIAN = ("cuota", "conexion", "servicio")  # solo estos fallos pasan al proveedor secundario
ESTADOS = {"sin_clave": "Sin clave", "guardada": "Clave guardada", "ok": "Conectado", "clave": "Clave no válida",
           "cuota": "Sin cuota o saldo", "acceso": "Sin acceso", "conexion": "Sin conexión", "servicio": "No disponible"}
MENSAJES = {"clave": "La clave de %s no es válida.", "cuota": "La cuenta de %s llegó a su límite de uso o no tiene saldo.",
            "acceso": "Tu cuenta de %s no tiene acceso a esta función.", "conexion": "Sin conexión con %s.",
            "servicio": "%s no está disponible en este momento."}
REVISAR = {"Google": "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000",
           "OpenAI": "https://api.openai.com/v1/models"}
DESCANSO = 300  # segundos sin volver a intentar primero con el que falló


class Fallo(Exception):
    def __init__(self, tipo, proveedor):
        super().__init__(MENSAJES[tipo] % proveedor)
        self.tipo, self.proveedor = tipo, proveedor


def tipo_de(codigo, cuerpo=""):
    """Traduce una respuesta HTTP de cualquiera de los dos servicios."""
    if codigo == 401 or (codigo == 400 and ("API_KEY_INVALID" in cuerpo or "API key not valid" in cuerpo)):
        return "clave"
    if codigo == 429:
        return "cuota"
    if codigo in (403, 404):
        return "acceso"
    if codigo >= 500:
        return "servicio"
    return None


def clasificar(error, proveedor):
    """Fallo reconocido o None si no es un problema del proveedor."""
    if isinstance(error, Fallo):
        return error
    if isinstance(error, HTTPError):
        try:
            cuerpo = error.read().decode("utf-8", "replace")
        except Exception:
            cuerpo = ""
        tipo = tipo_de(error.code, cuerpo)
        return Fallo(tipo, proveedor) if tipo else None
    if isinstance(error, (OSError, TimeoutError)):
        return Fallo("conexion", proveedor)
    return None


def cabeceras(proveedor, clave):
    return {"x-goog-api-key": clave} if proveedor == "Google" else {"Authorization": "Bearer " + clave}


def validar(proveedor, clave, abrir=urlopen):
    """Consulta la lista de modelos (no consume saldo). Devuelve (estado, modelos)."""
    try:
        with abrir(Request(REVISAR[proveedor], headers=cabeceras(proveedor, clave)), timeout=15) as r:
            datos = json.load(r)
    except Exception as error:
        fallo = clasificar(error, proveedor)
        return (fallo.tipo if fallo else "servicio"), []
    return "ok", datos.get("models") or datos.get("data") or []


class Gestor:
    """`leer(nombre, defecto)` y `escribir(nombre, valor)` guardan las preferencias; `llaves` guarda las claves."""

    def __init__(self, llaves, leer, escribir, servicio, abrir=urlopen, reloj=time.monotonic):
        self.llaves, self.leer, self.escribir, self.servicio = llaves, leer, escribir, servicio
        self.abrir, self.reloj = abrir, reloj
        self.estados, self.caidos, self.modelos = {}, {}, {}
        self.usado = None
        self.candado = threading.RLock()
        self.al_cambiar = lambda: None  # avisa a la pantalla
        self.ajustar()

    # Claves
    def clave(self, proveedor):
        try:
            return (self.llaves.get_password(self.servicio, proveedor) or "").strip()
        except Exception:
            return ""

    def con_clave(self):
        return [p for p in NOMBRES if self.clave(p)]

    def guardar(self, proveedor, valor):
        """Comprueba antes de guardar: una clave rechazada no reemplaza a la que funciona."""
        valor = valor.strip()
        if not valor:
            return "sin_clave"
        estado, modelos = validar(proveedor, valor, self.abrir)
        if estado == "clave":
            if not self.clave(proveedor):
                self.estados[proveedor] = "clave"
            self.al_cambiar()
            return estado
        self.llaves.set_password(self.servicio, proveedor, valor)
        self._olvidar(proveedor)
        self.estados[proveedor] = estado
        self.modelos[proveedor] = modelos
        self.ajustar()
        self.al_cambiar()
        return estado

    def borrar(self, proveedor):
        if self.clave(proveedor):
            self.llaves.delete_password(self.servicio, proveedor)
        self._olvidar(proveedor)
        self.ajustar()
        self.al_cambiar()

    def comprobar(self, proveedor):
        clave = self.clave(proveedor)
        if clave:
            self.estados[proveedor], self.modelos[proveedor] = validar(proveedor, clave, self.abrir)
        self.al_cambiar()
        return self.estado(proveedor)

    def _olvidar(self, proveedor):
        self.estados.pop(proveedor, None)
        self.modelos.pop(proveedor, None)
        self.caidos.pop(proveedor, None)
        if self.usado == proveedor:
            self.usado = None

    # Preferencias
    @property
    def principal(self):
        valor = self.leer("motor", "Google")
        return valor if valor in NOMBRES else "Google"

    @principal.setter
    def principal(self, valor):
        if valor in NOMBRES:
            self.escribir("motor", valor)
            if self.secundario == valor:
                self.escribir("secundario", "")
            self.usado, self.caidos = None, {}
            self.al_cambiar()

    @property
    def secundario(self):
        valor = self.leer("secundario", "")
        return valor if valor in NOMBRES and valor != self.principal else ""

    @secundario.setter
    def secundario(self, valor):
        self.escribir("secundario", valor if valor in NOMBRES and valor != self.principal else "")
        self.al_cambiar()

    @property
    def automatico(self):
        return str(self.leer("automatico", False)).lower() == "true"

    @automatico.setter
    def automatico(self, valor):
        self.escribir("automatico", bool(valor))
        self.al_cambiar()

    def ajustar(self):
        """Con una sola clave registrada, ese proveedor pasa a ser el principal."""
        tienen = self.con_clave()
        if tienen and self.principal not in tienen:
            if self.secundario == tienen[0]:
                self.escribir("secundario", "")
            self.escribir("motor", tienen[0])

    # Uso
    def orden(self):
        """Proveedores que se pueden usar ahora, en el orden en que se intentan."""
        lista = [self.principal]
        if self.automatico and self.secundario:
            lista.append(self.secundario)
        lista = [p for p in lista if self.clave(p)]
        ahora = self.reloj()
        return sorted(lista, key=lambda p: ahora - self.caidos.get(p, -DESCANSO) < DESCANSO)

    @property
    def activo(self):
        orden = self.orden()
        return self.usado if self.usado in orden else orden[0] if orden else self.principal

    def estado(self, proveedor):
        if not self.clave(proveedor):
            return "clave" if self.estados.get(proveedor) == "clave" else "sin_clave"
        return self.estados.get(proveedor, "guardada")

    def funciona(self, proveedor):
        with self.candado:
            cambio = self.usado != proveedor or self.estados.get(proveedor) != "ok"
            self.usado, self.estados[proveedor] = proveedor, "ok"
            self.caidos.pop(proveedor, None)
        if cambio:
            self.al_cambiar()

    def fallo(self, fallo):
        """Anota el fallo. Devuelve el proveedor que debe seguir, o None."""
        with self.candado:
            self.estados[fallo.proveedor] = fallo.tipo
            siguiente = None
            if fallo.tipo in CAMBIAN:
                self.caidos[fallo.proveedor] = self.reloj()
                siguiente = next((p for p in self.orden() if p != fallo.proveedor), None)
                if siguiente:
                    self.usado = siguiente
        self.al_cambiar()
        return siguiente

    def ejecutar(self, funcion):
        """funcion(proveedor, clave). Si el proveedor falla y está autorizado, sigue con el secundario."""
        orden = self.orden()
        if not orden:
            raise Fallo("clave", self.principal)
        for n, proveedor in enumerate(orden):
            try:
                resultado = funcion(proveedor, self.clave(proveedor))
            except Exception as error:
                fallo = clasificar(error, proveedor)
                if fallo is None:
                    raise
                self.fallo(fallo)
                if fallo.tipo in CAMBIAN and n + 1 < len(orden):
                    continue
                raise fallo from error
            self.funciona(proveedor)
            return resultado
