"""Convierte un texto en voz (int16 mono, 24 kHz) con la cuenta que la persona ya usa."""
import asyncio
import base64
import json
from urllib.request import Request, urlopen

import numpy as np

from proveedores import Fallo, tipo_de

LEER = "You are a voice actor. Say exactly the text you receive, word for word, and nothing else."


def _google(texto, clave, abrir=urlopen):
    url = ("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-lite-tts:generateContent")
    datos = {"contents": [{"role": "user", "parts": [{"text": texto}]}],
             "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                 "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}}}}
    pedido = Request(url, data=json.dumps(datos).encode(),
                     headers={"x-goog-api-key": clave, "Content-Type": "application/json"})
    with abrir(pedido, timeout=30) as r:
        partes = json.load(r)["candidates"][0]["content"]["parts"]
    crudo = b"".join(base64.b64decode(p["inlineData"]["data"]) for p in partes if "inlineData" in p)
    return crudo


def _muestras(crudo):
    if crudo[:4] == b"RIFF":
        crudo = crudo[crudo.index(b"data") + 8:]
    return np.frombuffer(crudo[:len(crudo) // 2 * 2], np.int16)


async def _openai(texto, clave, conectar):
    ws = await asyncio.wait_for(conectar("wss://api.openai.com/v1/realtime?model=gpt-realtime-2.1-mini",
                                         additional_headers={"Authorization": "Bearer " + clave}), 15)
    audio = []
    try:
        await ws.send(json.dumps({"type": "session.update", "session": {
            "type": "realtime", "instructions": LEER, "output_modalities": ["audio"],
            "audio": {"output": {"format": {"type": "audio/pcm", "rate": 24000}}}}}))
        await ws.send(json.dumps({"type": "conversation.item.create", "item": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": "Say exactly: " + texto}]}}))
        await ws.send(json.dumps({"type": "response.create"}))
        while True:
            e = json.loads(await asyncio.wait_for(ws.recv(), 20))
            if e["type"] == "response.output_audio.delta":
                audio.append(base64.b64decode(e["delta"]))
            elif e["type"] == "response.done":
                if (e.get("response") or {}).get("status") != "completed":
                    raise ConnectionError("voz incompleta")
                return b"".join(audio)
            elif e["type"] == "error":
                error = e.get("error") or {}
                codigo = error.get("code") or error.get("type")
                if codigo in ("invalid_api_key", "insufficient_quota"):
                    raise Fallo("clave" if codigo == "invalid_api_key" else "cuota", "OpenAI")
                raise ConnectionError(error.get("message", "error de voz"))
    finally:
        await ws.close()


def hablar(texto, motor, clave, conectar=None):
    try:
        crudo = _google(texto, clave) if motor == "Google" else asyncio.run(_openai(texto, clave, conectar))
    except Exception as error:
        http = getattr(getattr(error, "response", None), "status_code", None)
        if http and tipo_de(http):
            raise Fallo(tipo_de(http), motor) from error
        raise
    muestras = _muestras(crudo)
    if len(muestras) < 2400:
        raise ConnectionError("no llegó la voz")
    return muestras


def lento(muestras, factor=1.25, ventana=960):
    """Más despacio sin cambiar el tono (superposición de ventanas alineadas)."""
    x = muestras.astype(np.float32)
    salto, onda = ventana // 2, np.hanning(ventana).astype(np.float32)
    total = int(len(x) * factor)
    y, peso = np.zeros(total + 2 * ventana, np.float32), np.zeros(total + 2 * ventana, np.float32)
    previo = 0
    for k in range(0, max(0, total - ventana), salto):
        base = int(k / factor)
        if k:
            ideal = x[previo + salto:previo + salto + salto]
            mejor, nota = base, -np.inf
            for d in range(-240, 241, 12):
                i = base + d
                if 0 <= i and i + ventana <= len(x) and len(ideal) == salto:
                    n = float(ideal @ x[i:i + salto])
                    if n > nota:
                        mejor, nota = i, n
            base = mejor
        if base + ventana > len(x):
            break
        y[k:k + ventana] += x[base:base + ventana] * onda
        peso[k:k + ventana] += onda
        previo = base
        fin = k + ventana
    if len(x) <= ventana * 2:
        return muestras
    return np.clip(y[:fin] / np.maximum(peso[:fin], .05), -32768, 32767).astype(np.int16)
