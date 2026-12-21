# Windows meeting integration

Authorized reference: https://github.com/wquguru/cicada/tree/main/windows

Scope: Zoom, Microsoft Teams, Google Meet and other meeting applications through system audio capture and virtual microphone routing, subject to actual compatibility tests. Use OpenAI online and Meta offline where supported. One fixed output voice, no voice selector, no RVC. Keep Android priority and do not modify Android implementation for this Windows work.

Implementation gates: inspect upstream source and license; verify WASAPI loopback and microphone capture; prevent feedback loops; route translated audio to a virtual microphone; display bilingual captions; test each platform independently. No claim of compatibility until tested.
