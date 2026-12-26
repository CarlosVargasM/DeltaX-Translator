"""Local bidirectional translation using Argos/CTranslate2."""
import os
# The sentence models packed with Argos are read with an old format that PyTorch 2.6 refuses;
# the alternative included in Argos does not use PyTorch.
os.environ.setdefault("ARGOS_CHUNK_TYPE", "MINISBD")
# On processors without VNNI (AMD EPYC 7763, many laptops) the int8 models repeat one word without end.
os.environ.setdefault("ARGOS_COMPUTE_TYPE", "float32")
from local_models import verified_model_source
from threading import RLock
from argostranslate import package
import ctranslate2
from pickle import UnpicklingError
from pathlib import Path
import re

SENTENCE_END = re.compile(r"[.!?…]+[\"'»”’)\]]*\s+|\n+")
TITLES = frozenset("ee sr sra srta dr dra mr mrs ms prof ing lic st av".split())
ABBREVIATIONS = frozenset("a p m uu ud uds etc núm pág vs approx".split())

def sentences(text):
    """Split text into sentences, keeping titles, initials and common abbreviations together."""
    parts, start = [], 0
    for end in SENTENCE_END.finditer(text):
        before = re.search(r"(\w+)$", text[start:end.start()])
        word = before.group(1) if before else ""
        if end.group().strip() == ".":
            if word.lower() in TITLES or (len(word) == 1 and word.isupper()):
                continue
            if word.lower() in ABBREVIATIONS and text[end.end():end.end() + 1].islower():
                continue
        parts.append(text[start:end.end()].strip())
        start = end.end()
    parts.append(text[start:].strip())
    return [part for part in parts if part]

def fragments(text):
    """Count sentences and their comma-separated parts, since a model may join sentences with commas."""
    return sum(len(re.split(r"[,;:]\s+", part)) for part in sentences(text))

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
                return self._translate_marian(text, pair)
            return self._translate_argos(text, source, target)

    def _translate_marian(self, text, pair):
        """Translate the whole text for context; go sentence by sentence if any was dropped."""
        import torch
        tokenizer, engine = self.models[pair]
        parts = sentences(text)
        inputs = tokenizer(text, return_tensors='pt')
        if len(inputs['input_ids'][0]) <= 512:
            with torch.inference_mode():
                output = engine.generate(**inputs.to(self.device))
            result = tokenizer.decode(output[0], skip_special_tokens=True)
            if (len(parts) < 2 or len(sentences(result)) >= len(parts)
                    or fragments(result) >= fragments(text)):
                return result
        if len(parts) < 2:
            words = text.split()
            if len(words) < 2:
                raise ValueError("Text too long for the local translation model")
            middle = len(words) // 2
            parts = [" ".join(words[:middle]), " ".join(words[middle:])]
        return " ".join(self._translate_marian(part, pair) for part in parts)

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
        result = " ".join(parts)
        separate = sentences(text)
        # The model translates sentence by sentence and may drop some of them; isolated short
        # sentences lose context, so they are separated only when the result has fewer.
        if len(ids) <= capacity and 1 < len(separate) and len(sentences(result)) < len(separate) and fragments(result) < fragments(text):
            return " ".join(self._translate_nllb(part, source, target) for part in separate)
        return result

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
