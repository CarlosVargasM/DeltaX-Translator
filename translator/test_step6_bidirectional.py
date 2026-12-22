import asyncio
import base64
import json
import os
import unittest
from unittest.mock import patch
from bidirectional import BidirectionalSession

class Socket:
    def __init__(self):
        self.messages = []
        self.events = asyncio.Queue()
    async def __aenter__(self):
        return self
    async def __aexit__(self, *args):
        pass
    async def send(self, raw):
        event = json.loads(raw)
        self.messages.append(event)
        if event["type"] == "session.input_audio_buffer.append":
            await self.events.put({"type":"session.output_audio.delta","delta":event["audio"]})
            await self.events.put({"type":"session.output_transcript.delta","delta":event["audio"]})
        if event["type"] == "session.close":
            await self.events.put({"type":"session.closed"})
    def __aiter__(self):
        return self
    async def __anext__(self):
        return json.dumps(await self.events.get())

class TestBidirectional(unittest.IsolatedAsyncioTestCase):
    async def test_independent_channels(self):
        sockets = []
        def connect(*args, **kwargs):
            socket = Socket()
            sockets.append(socket)
            return socket
        async def source(data):
            yield data
        audio = [[], []]
        transcripts = [[], []]
        def sink(target):
            async def receive(value):
                target.append(value)
            return receive
        with patch.dict(os.environ, {"OPENAI_API_KEY":"test"}):
            await asyncio.wait_for(BidirectionalSession(connect).run(
                [source(b"first"), source(b"second")],
                [sink(x) for x in audio], [sink(x) for x in transcripts]), 5)
        self.assertEqual(audio, [[b"first"], [b"second"]])
        self.assertEqual(transcripts, [[base64.b64encode(b"first").decode()], [base64.b64encode(b"second").decode()]])
        self.assertEqual([s.messages[0]["session"]["audio"]["output"]["language"] for s in sockets], ["en","es"])
        self.assertTrue(all(s.messages[-1]["type"] == "session.close" for s in sockets))

if __name__ == "__main__":
    unittest.main()
