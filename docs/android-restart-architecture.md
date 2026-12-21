# Android restart architecture

Kotlin, independent of Cicada Android and RVC. Existing rejected APK is not the release baseline.

## Modules
- UI: Escritura, Conversación, Discurso (En vivo / Presentar texto), Reunión. Original and translated text, persistent state, start/pause/resume/stop, volume and Bluetooth routing.
- Text engine: GPT-4o, Spanish paired with English, Southern Quechua, Central Nahuatl, Haitian Creole; accuracy provisional.
- Live engine: GPT-Realtime-Translate, Spanish/English only; PCM 24 kHz mono, asynchronous capture and playback, leading/trailing silence regression, session lifecycle and cancellation.
- Prepared discourse: ordered paragraphs, translation review, single voice TTS, playback queue, progress and recovery.
- Offline engine interface: Meta SeamlessStreaming, unavailable until functional and device validation; no silent online fallback.
- Credentials: never embed API key in APK; runtime user-provided credential or authenticated backend, decision pending.
- Tests: unit state transitions, queue ordering, integration, device audio/Bluetooth, long sessions, memory/battery, offline, APK install.

Implementation order: independent state model, UI, text integration, live audio, prepared discourse, meeting, offline adapter, device tests. No claim of offline support until proven.
