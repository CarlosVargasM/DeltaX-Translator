"""Local bidirectional translation using Argos/CTranslate2."""
from threading import RLock
from argostranslate import package
import ctranslate2
from pathlib import Path

class Translation:
    def __init__(self, device="cpu", backend="marian"):
        self.backend = backend
        self.device = device
        self.lock = RLock()
        self.models = {}

    def translate(self, text, source, target=None):
        source = source.lower().split("-")[0]
        target = target or ("en" if source == "es" else "es")
        if source not in ("es", "en") or target not in ("es", "en"):
            raise ValueError("Supported languages: es, en")
        if not text.strip() or source == target:
            return text
        with self.lock:
            pair = source, target
            if self.backend == 'marian':
                from transformers import MarianMTModel, MarianTokenizer
                import torch
                if pair not in self.models:
                    name = f'Helsinki-NLP/opus-mt-{source}-{target}'
                    try:
                        tokenizer = MarianTokenizer.from_pretrained(name)
                        engine = MarianMTModel.from_pretrained(name).to(self.device).eval()
                        self.models[pair] = (tokenizer, engine)
                    except (OSError, ValueError) as exc:
                        import logging
                        logging.warning('Marian model load failed for %s: %s; trying Argos', pair, exc)
                        return self._translate_argos(text, source, target)
                tokenizer, engine = self.models[pair]
                inputs = tokenizer(text, return_tensors='pt').to(self.device)
                with torch.inference_mode():
                    output = engine.generate(**inputs)
                return tokenizer.decode(output[0], skip_special_tokens=True)
            return self._translate_argos(text, source, target)

    def _translate_argos(self, text, source, target):
        from argostranslate import translate
        installed = package.get_installed_packages()
        if not any(p.from_code == source and p.to_code == target for p in installed):
            package.update_package_index()
            candidate = next((p for p in package.get_available_packages()
                              if p.from_code == source and p.to_code == target), None)
            if candidate is None:
                raise ValueError(f"No Argos model available for {source}->{target}")
            package.install_from_path(candidate.download())
        return translate.translate(text, source, target)

    def translate_recognition(self, result):
        text, language = result
        return self.translate(text, language)
