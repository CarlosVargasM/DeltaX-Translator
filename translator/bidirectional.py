"""Two independent realtime translation channels; audio endpoints supplied by host."""
import asyncio
import base64
import json
import os

URL = "wss://api.openai.com/v1/realtime/translations?model=gpt-realtime-translate"

class BidirectionalSession:
    def __init__(self, connect, source="es", target="en"):
        if {source, target} != {"es", "en"}:
            raise ValueError("Realtime pair not yet validated")
        self.connect = connect
        self.languages = (target, source)

    async def run(self, inputs, outputs, transcripts, originals=None):
        key = os.environ["OPENAI_API_KEY"]
        async def channel(index):
            async with self.connect(URL, additional_headers={"Authorization": "Bearer " + key}) as ws:
                await ws.send(json.dumps({"type":"session.update","session":{"audio":{"output":{"language":self.languages[index]}}}}))
                async def send():
                    async for pcm in inputs[index]:
                        await ws.send(json.dumps({"type":"session.input_audio_buffer.append","audio":base64.b64encode(pcm).decode("ascii")}))
                    await ws.send(json.dumps({"type":"session.close"}))
                async def receive():
                    async for raw in ws:
                        event = json.loads(raw)
                        kind = event["type"]
                        if kind == "session.output_audio.delta":
                            await outputs[index](base64.b64decode(event["delta"]))
                        elif kind == "session.input_transcript.delta" and originals is not None:
                            await originals[index](event["delta"])
                        elif kind == "session.output_transcript.delta":
                            await transcripts[index](event["delta"])
                        elif kind == "error":
                            raise RuntimeError(event.get("error",{}).get("message","Realtime error"))
                        elif kind == "session.closed":
                            return
                async with asyncio.TaskGroup() as group:
                    group.create_task(send())
                    group.create_task(receive())
        async with asyncio.TaskGroup() as group:
            group.create_task(channel(0))
            group.create_task(channel(1))
