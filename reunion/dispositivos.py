"""Encuentra micrófono, audífonos y los dos cables virtuales."""
import re

CABLE = re.compile(r"\b(hi-?fi cable|cable(?:-[a-d])?)\s+(input|output)\b", re.I)


def cable_de(nombre):
    hallado = CABLE.search(nombre)
    return (hallado.group(1).upper(), hallado.group(2).lower()) if hallado else None


def listar(sd):
    """Solo WASAPI: evita ver cada equipo repetido por cada sistema de audio."""
    apis = sd.query_hostapis()
    elegido = next((i for i, a in enumerate(apis) if "WASAPI" in a["name"].upper()), None)
    if elegido is None:
        return [], None, None
    lista = [dict(id=i, nombre=d["name"], entrada=d["max_input_channels"], salida=d["max_output_channels"])
             for i, d in enumerate(sd.query_devices()) if d["hostapi"] == elegido]
    return lista, apis[elegido]["default_input_device"], apis[elegido]["default_output_device"]


def ordenar(lista, predeterminado, lado):
    fisicos = [d for d in lista if d[lado] and not cable_de(d["nombre"])]
    return sorted(fisicos, key=lambda d: d["id"] != predeterminado)


def cables(lista):
    """Devuelve dos cables completos: [hacia Meet, desde Meet]."""
    pares = {}
    for d in lista:
        hallado = cable_de(d["nombre"])
        if hallado:
            nombre, lado = hallado
            if (lado == "input" and d["salida"]) or (lado == "output" and d["entrada"]):
                pares.setdefault(nombre, {})[lado] = d
    return [pares[n] for n in sorted(pares) if len(pares[n]) == 2][:2]
