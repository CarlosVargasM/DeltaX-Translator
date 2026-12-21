# Discurso — Presentar texto

Requisito adicional solicitado: incorporar un texto largo para presentar dentro del modo Discurso.

## Diseño propuesto
- Mantener traducción de discurso en vivo.
- Añadir opción Presentar texto: pegar, escribir y editar discurso extenso; traducir antes de presentar; visualizar original y traducción; reproducir traducción con voz automática única; iniciar, pausar, reanudar y detener.
- Procesar por párrafos conservando orden y contexto, sin omisiones ni duplicaciones; indicar progreso y errores.
- Pruebas de aceptación: discursos de 5, 15 y 30 minutos, español e inglés inicialmente para reproducción vocal; verificar integridad, continuidad y controles. Duraciones propuestas para evaluación, no límites del producto.

Estado: requisito registrado; implementación y pruebas pendientes.

## Aclaración de navegación
Discurso es un único modo principal. Dentro de él, ofrecer En vivo, Subir texto (selector de archivo local opcional) y Escribir o pegar texto. No exigir archivo para iniciar discurso en vivo. Ajustar RestartScreen para agrupar estas opciones; implementación pendiente.
