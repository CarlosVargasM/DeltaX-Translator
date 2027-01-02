"""Experto con cualquiera de los dos proveedores: texto, transcripción y búsqueda en documentos."""
import base64
import json
import re
from urllib.request import Request

from proveedores import cabeceras, validar

from .listening import Transcriber, wav
from .provider import OpenAIProvider
from .research import request

GOOGLE = "https://generativelanguage.googleapis.com/v1beta/"
OIR = ("Transcribe literalmente el audio. Puede estar en español o en inglés: escríbelo en el idioma en que se habla. "
       "Devuelve solo la transcripción. Si no hay habla, no devuelvas nada.")


def elegir_modelo(modelos, vectores=False):
    """Elige entre los modelos que la propia cuenta declara: no fija un nombre que pueda retirarse."""
    metodo = "embedContent" if vectores else "generateContent"
    nombres = [m.get("name", "").split("/")[-1] for m in modelos
               if metodo in m.get("supportedGenerationMethods", [metodo])]
    if vectores:
        preferidos = [n for n in nombres if "embedding" in n]
        return "gemini-embedding-001" if "gemini-embedding-001" in preferidos else next(iter(sorted(preferidos)), None)
    if "gemini-flash-latest" in nombres:
        return "gemini-flash-latest"
    for patron in (r"gemini-([\d.]+)-flash", r"gemini-([\d.]+)-flash-lite"):
        hallados = [(tuple(int(x) for x in m.group(1).split(".") if x), n) for n in nombres
                    if (m := re.fullmatch(patron, n))]
        if hallados:
            return max(hallados)[1]
    return next((n for n in nombres if n.startswith("gemini")
                 and not re.search(r"tts|live|image|embedding|audio|robotics", n)), None)


class IA:
    def __init__(self, gestor, transporte=request, abrir=None):
        self.gestor, self.transporte, self.abrir = gestor, transporte, abrir or gestor.abrir
        self.openai = {}

    # Google
    def _modelo(self, clave, vectores=False):
        modelos = self.gestor.modelos.get("Google")
        if not modelos:
            estado, modelos = validar("Google", clave, self.abrir)
            if estado == "ok":
                self.gestor.modelos["Google"] = modelos
        nombre = elegir_modelo(modelos or [], vectores)
        return nombre or ("gemini-embedding-001" if vectores else "gemini-flash-latest")

    def _google(self, ruta, clave, datos):
        pedido = Request(GOOGLE + ruta, data=json.dumps(datos).encode(),
                         headers=dict(cabeceras("Google", clave), **{"Content-Type": "application/json"}))
        with self.abrir(pedido, timeout=30) as r:
            return json.load(r)

    def _generar(self, clave, partes, sistema=None, como_json=False, puede_callar=False):
        datos = {"contents": [{"role": "user", "parts": partes}]}
        if sistema:
            datos["systemInstruction"] = {"parts": [{"text": sistema}]}
        if como_json:
            datos["generationConfig"] = {"responseMimeType": "application/json"}
        respuesta = self._google("models/%s:generateContent" % self._modelo(clave), clave, datos)
        candidato = (respuesta.get("candidates") or [{}])[0]
        if candidato.get("finishReason", "STOP") != "STOP":
            raise ValueError("Incomplete Google response")
        texto = "".join(p.get("text", "") for p in candidato.get("content", {}).get("parts", []) if not p.get("thought"))
        if not texto.strip() and not puede_callar:
            raise ValueError("Empty Google response")
        return texto.strip()

    # Las tres funciones que usa Experto
    def pensar(self, prompt, datos):
        def hacer(proveedor, clave):
            if proveedor == "Google":
                return self._generar(clave, [{"text": json.dumps(datos, ensure_ascii=False)}], prompt, "JSON" in prompt)
            ia = self.openai.get(clave)
            if ia is None:
                ia = self.openai[clave] = OpenAIProvider(key=clave, effort="none", transport=self.transporte)
            return ia(prompt, datos)
        return self.gestor.ejecutar(hacer)

    def transcribir(self, muestras):
        def hacer(proveedor, clave):
            if proveedor == "Google":
                audio = {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav(muestras)).decode()}}
                return self._generar(clave, [{"text": OIR}, audio], puede_callar=True)
            return Transcriber(clave, opener=self.abrir)(muestras)
        return self.gestor.ejecutar(hacer)

    def _vectores(self, proveedor, clave, textos):
        if proveedor == "Google":
            modelo = self._modelo(clave, True)
            salida = []
            for i in range(0, len(textos), 64):
                r = self._google("models/%s:batchEmbedContents" % modelo, clave, {"requests": [
                    {"model": "models/" + modelo, "content": {"parts": [{"text": t}]}} for t in textos[i:i + 64]]})
                salida += [v["values"] for v in r["embeddings"]]
            return salida
        salida = []
        for i in range(0, len(textos), 64):
            datos = self.transporte("https://api.openai.com/v1/embeddings", clave,
                                    {"model": "text-embedding-3-small", "input": textos[i:i + 64]})["data"]
            salida += [d["embedding"] for d in sorted(datos, key=lambda d: d["index"])]
        return salida

    def vectores(self, textos):
        """(proveedor, vectores). Los de un proveedor no se comparan con los del otro."""
        return self.gestor.ejecutar(lambda p, c: (p, self._vectores(p, c, textos)))
