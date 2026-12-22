"""Measure actual processing latency and reuse loaded models."""
from collections import defaultdict, deque
from threading import RLock
from time import perf_counter
from contextlib import contextmanager
from statistics import median

class Metrics:
    def __init__(self):
        self.samples = defaultdict(lambda: deque(maxlen=1000))
        self.lock = RLock()

    @contextmanager
    def measure(self, stage):
        start = perf_counter()
        try:
            yield
        finally:
            with self.lock:
                self.samples[stage].append((perf_counter()-start)*1000)

    def snapshot(self):
        with self.lock:
            return {name: {"count": len(values), "median_ms": median(values),
                           "last_ms": values[-1]}
                    for name, values in self.samples.items() if values}

class MeasuredTranslation:
    def __init__(self, engine, metrics):
        self.engine, self.metrics = engine, metrics

    def warmup(self):
        self.engine.translate("Hola", "es", "en")
        self.engine.translate("Hello", "en", "es")

    def translate(self, *args, **kwargs):
        with self.metrics.measure("translation"):
            return self.engine.translate(*args, **kwargs)

class MeasuredVoice:
    def __init__(self, engine, metrics):
        self.engine, self.metrics = engine, metrics

    def synthesize(self, *args, **kwargs):
        with self.metrics.measure("synthesis"):
            return self.engine.synthesize(*args, **kwargs)

class MeasuredRouting:
    def __init__(self, routing, metrics):
        self.routing, self.metrics = routing, metrics

    def send(self, *args, **kwargs):
        with self.metrics.measure("audio_output_including_playback"):
            return self.routing.send(*args, **kwargs)
