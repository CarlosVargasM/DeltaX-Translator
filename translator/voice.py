"""Local voice cloning. Reference audio stays on the user's computer."""
from local_models import verified_model_source
from pathlib import Path
from threading import RLock
import numpy as np
import torch
from qwen_tts import Qwen3TTSModel

class Voice:
    LANGUAGES = {"es": "Spanish", "en": "English"}

    def __init__(self, device="cpu"):
        self.lock = RLock()
        self.prompt = None
        self.model = Qwen3TTSModel.from_pretrained(
            verified_model_source("Qwen/Qwen3-TTS-12Hz-0.6B-Base"),
            device_map=device,
            dtype=torch.float32 if device == "cpu" else torch.bfloat16,
            attn_implementation="eager")

    def enroll(self, reference_audio, transcript):
        path = Path(reference_audio).expanduser().resolve(strict=True)
        if not path.is_file() or not transcript.strip():
            raise ValueError("Provide a local voice recording and its transcript")
        with self.lock, torch.inference_mode():
            self.prompt = self.model.create_voice_clone_prompt(
                ref_audio=str(path), ref_text=transcript.strip())

    def synthesize(self, text, language):
        if language not in self.LANGUAGES:
            raise ValueError("Supported languages: es, en")
        if not text.strip():
            raise ValueError("Empty speech text")
        with self.lock, torch.inference_mode():
            if self.prompt is None:
                raise RuntimeError("Enroll your voice first")
            waves, rate = self.model.generate_voice_clone(
                text=text, language=self.LANGUAGES[language],
                voice_clone_prompt=self.prompt)
            return np.asarray(waves[0], dtype=np.float32), int(rate)

    def clear_voice(self):
        with self.lock:
            self.prompt = None
