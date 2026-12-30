"""Dónde va la ventana flotante: tamaños, bordes y zona libre de la videollamada."""

TAMANOS = {"burbuja": (80, 80), "traduccion": (500, 196), "conversacion": (420, 520), "experto": (420, 640),
           "opciones": (420, 660), "guardar": (420, 276)}
MINIMOS = {"traduccion": (360, 140), "conversacion": (360, 340), "experto": (360, 440)}
IMAN = 28
BARRA = 96     # Meet, Teams y Zoom tienen sus botones abajo
CENTRO = 0.42  # mitad de la franja central donde están esos botones


def dentro(x, y, an, al, z):
    """z = (x, y, ancho, alto) útil de la pantalla."""
    return (int(min(max(x, z[0]), max(z[0], z[0] + z[2] - an))), int(min(max(y, z[1]), max(z[1], z[1] + z[3] - al))))


def libre(x, y, an, al, z):
    """Sube la ventana si tapa la barra de botones de la videollamada (abajo, al centro)."""
    x, y = dentro(x, y, an, al, z)
    izq, der = z[0] + z[2] * (0.5 - CENTRO / 2), z[0] + z[2] * (0.5 + CENTRO / 2)
    fondo = z[1] + z[3] - BARRA
    if y + al > fondo and x < der and x + an > izq:
        y = max(z[1], int(fondo - al))
    return x, y


def acoplar(x, y, an, al, z):
    if abs(x - z[0]) <= IMAN:
        x = z[0]
    elif abs(x + an - z[0] - z[2]) <= IMAN:
        x = z[0] + z[2] - an
    if abs(y - z[1]) <= IMAN:
        y = z[1]
    elif abs(y + al - z[1] - z[3]) <= IMAN:
        y = z[1] + z[3] - al
    return x, y


def redimensionar(x, y, an, al, nan, nal, z):
    """Al cambiar de modo conserva el borde más cercano, para que no salte de lugar."""
    if x + an / 2 > z[0] + z[2] / 2:
        x = x + an - nan
    if y + al / 2 > z[1] + z[3] / 2:
        y = y + al - nal
    return libre(x, y, nan, nal, z)
