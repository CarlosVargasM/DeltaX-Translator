"""Local bidirectional translation using Argos/CTranslate2."""
from local_models import verified_model_source
from threading import RLock
from argostranslate import package
import ctranslate2
from pickle import UnpicklingError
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
        target = target.lower().split("-")[0]
        supported = ("es", "en", "qu", "ht")
        if source not in supported or target not in supported:
            raise ValueError("No validated translation model for requested language")
        if source != target and text.strip() and (source in ("qu", "ht") or target in ("qu", "ht")):
            with self.lock:
                return self._translate_nllb(text, source, target)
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
                        tokenizer = MarianTokenizer.from_pretrained(verified_model_source(name))
                        engine = MarianMTModel.from_pretrained(verified_model_source(name)).to(self.device).eval()
                        self.models[pair] = (tokenizer, engine)
                    except (OSError, ValueError, UnpicklingError) as exc:
                        import logging
                        logging.warning('Marian model load failed for %s: %s; trying Argos', pair, exc)
                        return self._translate_argos(text, source, target)
                tokenizer, engine = self.models[pair]
                inputs = tokenizer(text, return_tensors='pt').to(self.device)
                with torch.inference_mode():
                    output = engine.generate(**inputs)
                return tokenizer.decode(output[0], skip_special_tokens=True)
            return self._translate_argos(text, source, target)

    def _translate_nllb(self, text, source, target):
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        import torch
        codes = {"es": "spa_Latn", "en": "eng_Latn", "qu": "quy_Latn", "ht": "hat_Latn"}
        key = ("nllb", source)
        name = "facebook/nllb-200-distilled-600M"
        if key not in self.models:
            tokenizer = AutoTokenizer.from_pretrained(verified_model_source(name), src_lang=codes[source])
            engine = AutoModelForSeq2SeqLM.from_pretrained(verified_model_source(name)).to(self.device).eval()
            self.models[key] = (tokenizer, engine)
        tokenizer, engine = self.models[key]
        ids = tokenizer.encode(text, add_special_tokens=False)
        capacity = 512 - tokenizer.num_special_tokens_to_add(pair=False)
        parts = []
        def translate_batch(batch):
            inputs = tokenizer.prepare_for_model(batch, return_tensors="pt", add_special_tokens=True, return_attention_mask=True, prepend_batch_axis=True).to(self.device)
            with torch.inference_mode():
                output = engine.generate(**inputs, forced_bos_token_id=tokenizer.convert_tokens_to_ids(codes[target]), max_new_tokens=512)
            if output.shape[-1] >= 513:
                if len(batch) <= 1:
                    raise ValueError("Incomplete translation: model output capacity reached")
                middle = len(batch)//2
                return translate_batch(batch[:middle]) + translate_batch(batch[middle:])
            return [tokenizer.decode(output[0], skip_special_tokens=True)]
        for start in range(0, len(ids), capacity):
            parts.extend(translate_batch(ids[start:start+capacity]))
        return " ".join(parts)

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
