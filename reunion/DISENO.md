# DeltaX Translator para Windows: ventana flotante

## Diagnóstico de la versión anterior
Ocupaba 960×720 sobre la reunión, mostraba a la vez cables, motor y equipos, tenía dos cajas de texto con el mismo peso y transmitía la voz sin revisión. Experto era otro programa.

## Concepto
Una sola ventana nativa (Qt), sin marco, siempre visible si se quiere. Cuatro modos: burbuja, traducción, conversación y Experto. Lo técnico está en Preparación y Opciones. Nada se dice en la reunión sin una acción de la persona.

## Fichas
Todo sale de `ventana/Tema.qml`. Dominantes: marfil y tinta. Acción: verde, uno por vista. Experto: arena y ocre. Error: rojo crítico, siempre con texto. Contraste medido: tinta/marfil 16,4; gris/marfil 5,8; ocre texto/arena 5,9; blanco/verde 5,8. Con opacidad menor a 90 % el gris pasa a tinta. Movimiento de 140 a 360 ms, casi nulo si Windows tiene las animaciones apagadas.

## Decisiones técnicas
- Los motores de traducción (Google y OpenAI) no cambian. La pantalla anterior queda en `app.py`.
- Voz sintética: Gemini TTS o `gpt-realtime-2.1-mini`, porque `gpt-4o-mini-tts` se apaga el 6 de enero de 2027.
- Experto recibe el mismo audio de la reunión; no abre otro micrófono ni demora la traducción.
- Sin cables virtuales funciona el modo lectura con el sonido del computador; mientras suena una pronunciación, deja de escuchar.
- `expert/` es una copia ampliada del paquete de DeltaX-Expert.

## Pendiente
Windows real, Meet, Teams y Zoom, claves reales, latencia real, lector de pantalla, Android.
