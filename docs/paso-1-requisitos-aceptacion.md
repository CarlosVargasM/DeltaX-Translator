# Paso 1 — Requisitos y aceptación
## 3. Funcionales

| N.º | Requisito | Android | Windows | Reuniones virtuales |
|---:|---|---|---|---|
| 1 | Traducción escrita | Sí | Sí | Sí |
| 2 | Traducción vocal | Sí | Sí | Sí |
| 3 | Conversación bidireccional | Sí | Sí | Sí |
| 4 | Discurso en vivo | Sí | Sí | Sí |
| 5 | Discurso preparado e importación de texto | Sí | Sí | Sí |
| 6 | Traducción de reuniones | Sí | Sí | Sí |
| 7 | Detección automática del idioma | Sí | Sí | Sí |
| 8 | Selección manual de idiomas | Sí | Sí | Sí |
| 9 | Visualización del texto original y traducido | Sí | Sí | Sí |
| 10 | Reproducción automática, manual y repetición | Sí | Sí | Sí |
| 11 | Adaptación automática de voz sin selector | Sí | Sí | Sí |
| 12 | Control de volumen | Sí | Sí | Sí |
| 13 | Selección de dispositivos de audio | Sí | Sí | Sí |
| 14 | Bluetooth y USB | Sí | Sí | Sí |
| 15 | Inicio, pausa, reanudación y finalización | Sí | Sí | Sí |
| 16 | Indicadores permanentes de procesamiento | Sí | Sí | Sí |
| 17 | Gestión de errores y recuperación | Sí | Sí | Sí |
| 18 | Motor de traducción sin Internet | Sí | Sí | Sí |
| 19 | Traducción íntegra de discursos prolongados | Sí | Sí | Sí |
| 20 | Captura directa del audio de plataformas | Sí | Sí | Sí |
| 21 | Micrófono virtual | Sí | Sí | Sí |
| 22 | Traducción simultánea de ambos interlocutores | Sí | Sí | Sí |
| 23 | Subtítulos bilingües | Sí | Sí | Sí |
| 24 | Funcionamiento sin bots | Sí | Sí | Sí |

24 requisitos aplicables a cada aplicación. Modo local se refiere al motor, no a la conectividad de la plataforma.

## 4. Técnicos
Aplicaciones independientes; Android 14/15; Windows 10/11 como objetivo propuesto; reconocimiento, traducción y síntesis locales; adaptación vocal sin RVC; cinco idiomas y ocho direcciones; captura y procesamiento continuo simultáneo; detección vocal; reducción de ruido y eco; segmentación íntegra; contexto lingüístico; optimización de latencia, memoria, procesamiento y energía; reutilización de modelos; interfaz no bloqueante; colas; cancelación; tiempos máximos; liberación de recursos; protección de credenciales; registro de errores; integridad de modelos; instaladores independientes; pruebas unitarias, integración y funcionales; validación en dispositivos; modo local independiente de servidores. Reuniones: captura del sistema, micrófono virtual, canales separados y prevención de realimentación.

### Consideraciones técnicas específicas de Android

1. Compatibilidad con Android 14 y 15
2. Captura del audio de otras aplicaciones
3. Administración de permisos de captura de audio
4. Evaluación de MediaProjection y AudioPlaybackCapture
5. Resolver las restricciones del sistema para implementar el micrófono virtual
6. Enrutamiento independiente del audio original y traducido
7. Subtítulos bilingües superpuestos a otras aplicaciones
8. Procesamiento simultáneo de audio entrante y saliente
9. Funcionamiento sin bots
10. Compatibilidad con Zoom, Microsoft Teams, Google Meet y Webex

La captura de audio y el micrófono virtual son requisitos obligatorios cuya viabilidad técnica aún debe comprobarse.

## 7. Aceptación
Objetivos propuestos: instalación e inicio sin errores; 100% de funciones aplicables; exactitud semántica >=95%; reconocimiento >=95% de palabras correctas en audio limpio; mediana de latencia hasta audio inteligible <=2 s; ninguna omisión significativa; reproducción audible completa; sesión de 60 minutos sin interrupciones atribuibles a la app; interfaz sin bloqueos; Bluetooth/USB verificados; pausa/reanudación sin pérdida de contenido aceptado; recuperación sin cierre inesperado; reuniones bidireccionales verificadas en cuatro plataformas; traducción local sin Internet; credenciales protegidas; compatibilidad verificada.
Conservar aplazamientos y exclusiones vigentes. Estos criterios son especificaciones, no resultados de pruebas. Los umbrales y versiones Windows son decisiones propuestas, sujetas a revisión del usuario.
