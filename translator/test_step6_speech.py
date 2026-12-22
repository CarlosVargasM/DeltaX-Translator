import unittest
from queue import Queue
from threading import Event, Thread
from session import Session

class Translation:
    def translate(self, text, source, target):
        assert (text, source, target) == ("Buenos dias", "es", "en")
        return "Good morning"

class Voice:
    def synthesize(self, text, target):
        assert (text, target) == ("Good morning", "en")
        return b"pcm", 24000

class Recognition:
    def listen(self, input_device, stop):
        yield "Buenos dias", "es"
        stop.wait(5)

class SpeechTest(unittest.TestCase):
    def test_speech_pipeline(self):
        done = Event()
        errors, texts, audio = [], [], []
        def playback(wave, rate):
            audio.append((wave, rate))
            done.set()
        session = Session(Recognition(), None, Translation(), Voice(), playback,
                          lambda a,b: texts.append((a,b)), errors.append, target_language="en")
        session.start(0, None)
        try:
            self.assertTrue(done.wait(5), errors)
            self.assertEqual(texts, [("Buenos dias", "Good morning")])
            self.assertEqual(audio, [(b"pcm", 24000)])
            self.assertEqual(errors, [])
        finally:
            session.stop()
        self.assertEqual(session.threads, [])

if __name__ == "__main__":
    unittest.main()
