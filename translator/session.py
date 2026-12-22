"""Automatic utterance translation with independent incoming/outgoing channels."""
from threading import Event, Thread
from queue import Queue, Empty, Full
from collections import deque
from threading import RLock
from time import monotonic
from copy import deepcopy

class Session:
    def __init__(self, outgoing, incoming, translation, voice, send_audio,
                 receive_text, on_error, receive_audio=None, target_language=None):
        self.target_language = target_language
        self.outgoing = outgoing
        self.incoming = incoming
        self.translation = translation
        self.voice = voice
        self.send_audio = send_audio
        self.receive_text = receive_text
        self.receive_audio = receive_audio
        self.on_error = on_error
        self.stop_event = Event()
        self.running_gate = Event()
        self.running_gate.set()
        self.threads = []
        self.echo_lock = RLock()
        self.last_output = {True: deque(maxlen=1), False: deque(maxlen=1)}
        self.replay_lock = RLock()
        self.volume = 1.0
        self.last_played = {True: None, False: None}
        self.metrics = {True: deque(maxlen=1000), False: deque(maxlen=1000)}

    def start(self, microphone, meeting_capture):
        if self.threads:
            raise RuntimeError("Session already started")
        if self.incoming is not None and microphone == meeting_capture:
            raise ValueError("Use separate microphone and meeting capture devices")
        self.stop_event.clear()
        self.running_gate.set()
        for recognizer, device, outgoing in (
            (self.outgoing, microphone, True),
            (self.incoming, meeting_capture, False)):
            if recognizer is None:
                continue
            q = Queue(maxsize=32)
            audio_queue = Queue(maxsize=8)
            self.threads.extend([
                Thread(target=self._play, args=(audio_queue, outgoing), daemon=True),
                Thread(target=self._capture, args=(recognizer, device, q), daemon=True),
                Thread(target=self._process, args=(q, outgoing, audio_queue), daemon=True)])
        for thread in self.threads:
            thread.start()

    def _enqueue(self, queue, item):
        while not self.stop_event.is_set():
            try:
                queue.put(item, timeout=0.1)
                return True
            except Full:
                continue
        return False

    def _capture(self, recognizer, device, q):
        try:
            for result in recognizer.listen(input_device=device, stop=self.stop_event):
                if self.stop_event.is_set():
                    break
                if not self._enqueue(q, result):
                    break
        except Exception as exc:
            self.on_error(exc)
            self.stop_event.set()

    def _process(self, q, outgoing, audio_queue=None):
        try:
            while not self.stop_event.is_set():
                if not self.running_gate.wait(0.1) or self.stop_event.is_set():
                    continue
                try:
                    text, language = q.get(timeout=0.1)
                except Empty:
                    continue
                while not self.stop_event.is_set() and not self.running_gate.wait(0.1):
                    pass
                if self.stop_event.is_set():
                    break
                started = monotonic()
                target = self.target_language or ("en" if outgoing else "es")
                if self.target_language == "auto":
                    target = "es" if language.split("-")[0] == "en" else "en"
                try:
                    translated = text if language.split("-")[0] == target else self.translation.translate(text, language, target)
                    self.receive_text(text, translated)
                    translated_at = monotonic()
                    wave, rate = self.voice.synthesize(translated, target)
                except Exception as exc:
                    self.on_error(exc)
                    continue
                self.metrics[outgoing].append({'translation_seconds': translated_at - started, 'voice_seconds': monotonic() - translated_at})
                if audio_queue is not None:
                    if not self._enqueue(audio_queue, (wave, rate)):
                        break
                elif outgoing:
                    self._deliver(wave, rate, True)
                elif self.receive_audio is not None:
                    self._deliver(wave, rate, False)
        except Exception as exc:
            self.on_error(exc)
            self.stop_event.set()

    def _play(self, q, outgoing):
        try:
            while not self.stop_event.is_set():
                try:
                    wave, rate = q.get(timeout=0.1)
                except Empty:
                    continue
                while not self.stop_event.is_set() and not self.running_gate.wait(0.1):
                    pass
                if self.stop_event.is_set():
                    break
                sink = self.send_audio if outgoing else self.receive_audio
                if sink is not None:
                    self._deliver(wave, rate, outgoing)
        except Exception as exc:
            self.on_error(exc)
            self.stop_event.set()

    def set_volume(self, value):
        value = float(value)
        if not 0 <= value <= 1:
            raise ValueError("Volume must be between zero and one")
        with self.replay_lock:
            self.volume = value

    def _scaled(self, wave):
        if self.volume == 1:
            return wave
        if isinstance(wave, (list, tuple)):
            return [x * self.volume for x in wave]
        return wave * self.volume

    def _deliver(self, wave, rate, outgoing):
        sink = self.send_audio if outgoing else self.receive_audio
        if sink is None:
            return
        with self.replay_lock:
            sink(self._scaled(wave), rate)
            self.last_played[outgoing] = (deepcopy(wave), rate)

    def replay(self, outgoing=True):
        """Replay the last successfully played audio without another synthesis."""
        with self.replay_lock:
            cached = self.last_played[outgoing]
            sink = self.send_audio if outgoing else self.receive_audio
            if cached is None or sink is None:
                return False
            wave, rate = cached
            sink(self._scaled(deepcopy(wave)), rate)
            return True

    def pause(self):
        self.running_gate.clear()

    def resume(self):
        self.running_gate.set()

    def stop(self):
        self.stop_event.set()
        self.running_gate.set()
        for thread in self.threads:
            thread.join()
        self.threads.clear()
