import asyncio
import threading
import os
import sounddevice as sd
from websockets.asyncio.client import connect
from bidirectional import BidirectionalSession

class BidirectionalAudio:
    def __init__(self, inputs, outputs, receive, report, source='es', target='en'):
        if {source, target} != {'es', 'en'}:
            raise ValueError('Par de idiomas no validado')
        self.source, self.target = source, target
        if len(set(inputs)) != 2 or len(set(outputs)) != 2:
            raise ValueError("Se requieren dos entradas y dos salidas independientes")
        self.inputs, self.outputs = inputs, outputs
        self.receive, self.report = receive, report
        self.thread = None
        self.loop = None
        self.task = None
        self.stopping = threading.Event()

    def start(self):
        if not os.environ.get("OPENAI_API_KEY"):
            raise ValueError("Falta clave API")
        for device in self.inputs:
            sd.check_input_settings(device=device,channels=1,dtype="int16",samplerate=24000)
        for device in self.outputs:
            sd.check_output_settings(device=device,channels=1,dtype="int16",samplerate=24000)
        self.thread = threading.Thread(target=self._worker,daemon=True)
        self.thread.start()

    def _worker(self):
        try:
            asyncio.run(self._run())
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            self.report(str(exc))

    async def _run(self):
        self.loop = asyncio.get_running_loop()
        self.task = asyncio.current_task()
        if self.stopping.is_set():
            return
        from contextlib import ExitStack
        with ExitStack() as stack:
            ins = [stack.enter_context(sd.RawInputStream(device=d,samplerate=24000,channels=1,dtype="int16",blocksize=2400)) for d in self.inputs]
            outs = [stack.enter_context(sd.RawOutputStream(device=d,samplerate=24000,channels=1,dtype="int16")) for d in self.outputs]
            async def source(stream):
                while not self.stopping.is_set():
                    data, overflow = await asyncio.to_thread(stream.read,2400)
                    if overflow:
                        raise RuntimeError("Desbordamiento de entrada")
                    yield bytes(data)
            def sink(stream):
                async def write(data):
                    await asyncio.to_thread(stream.write,data)
                return write
            def transcript(index):
                async def emit(value):
                    self.receive("",(f"{self.source.upper()} → {self.target.upper()}: " if index == 0 else f"{self.target.upper()} → {self.source.upper()}: ")+value)
                return emit
            def original(index):
                async def emit(value):
                    self.receive((self.source if index == 0 else self.target).upper()+": "+value,"")
                return emit
            await BidirectionalSession(connect, self.source, self.target).run([source(s) for s in ins],[sink(s) for s in outs],[transcript(i) for i in range(2)],originals=[original(i) for i in range(2)])

    def stop(self):
        self.stopping.set()
        if self.loop and self.task and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.task.cancel)
        if self.thread:
            self.thread.join(timeout=5)
