"""Local microphone capture and automatic speech segmentation."""
import queue
from math import gcd
from scipy.signal import resample_poly
import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

class Recognition:
    def __init__(self, language=None, device="cpu", model=None):
        self.language = language
        self.audio_filter = None
        self.model = model or WhisperModel("small", device=device, compute_type="int8")

    def transcribe(self, audio):
        segments, info = self.model.transcribe(
            np.asarray(audio, dtype=np.float32).reshape(-1),
            language=self.language, vad_filter=True,
            multilingual=self.language is None,
            condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segments).strip(), info.language

    def transcribe_segments(self, audio):
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        segments, info = self.model.transcribe(audio, language=self.language, vad_filter=True, multilingual=self.language is None, condition_on_previous_text=False)
        for segment in segments:
            text = segment.text.strip()
            if not text:
                continue
            language = self.language or info.language
            if self.language is None:
                clip = audio[max(0,int(segment.start*16000)):min(len(audio),int(segment.end*16000))]
                if len(clip):
                    _, detected = self.model.transcribe(clip, language=None, vad_filter=False, condition_on_previous_text=False)
                    language = detected.language
            yield text, language

    def listen(self, input_device=None, stop=None, silence_seconds=0.6, sensitivity=0.008):
        frames = queue.Queue()
        rate = int(sd.query_devices(input_device, 'input')['default_samplerate'])
        divisor = gcd(rate, 16000)
        def callback(indata, count, timing, status):
            frames.put(indata[:, 0].copy())
        active = []
        quiet = 0
        with sd.InputStream(device=input_device, samplerate=rate, channels=1,
                            dtype="float32", blocksize=max(1, rate // 50), callback=callback):
            while stop is None or not stop.is_set():
                try:
                    frame = frames.get(timeout=0.1)
                except queue.Empty:
                    continue
                if rate != 16000:
                    frame = resample_poly(frame, 16000 // divisor, rate // divisor).astype(np.float32)
                if self.audio_filter is not None:
                    frame = self.audio_filter(frame)
                voiced = np.sqrt(np.mean(frame ** 2)) >= sensitivity
                if voiced:
                    active.append(frame)
                    quiet = 0
                elif active:
                    active.append(frame)
                    quiet += len(frame)
                    if quiet >= silence_seconds * 16000:
                        audio = np.concatenate(active)
                        active, quiet = [], 0
                        yield from self.transcribe_segments(audio)
