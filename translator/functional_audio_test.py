"""Exercise production ASR, translation and Piper on generated spoken fixtures.
No physical audio device required. Reports unsupported directions separately.

Required: Spanish and English with each other and with every other language that has
local models. Quechua-Haitian Creole is reported but not required, because the product
only covers directions that include Spanish or English. Nahuatl has no local translation
or voice model: the test checks that it is rejected instead of returning a wrong result.
"""
import json
import os
import unicodedata
from pathlib import Path
from time import perf_counter
import numpy as np
import torch
from scipy.signal import resample_poly
from math import gcd
from recognition import Recognition
from translation import Translation
from selected_voice import SelectedVoice

LANGUAGES = ("es", "en", "qu", "na", "ht")
CORE = ("es", "en")
UNSUPPORTED = ("na",)
# The MMS voices sample random noise, so a fixed seed keeps every run comparable.
SEED = int(os.environ.get("DELTAX_AUDIO_SEED", "0"))
# Phrase, words to recognize and topic. The phrases are ones the synthetic voices pronounce
# reliably: the Quechua voice adds noise to "Yaku munanchik." and the Haitian Creole voice
# does not pronounce "dlo" clearly, which says nothing about the recognizer.
FIXTURES = {
    "es": ("Buenos días, necesitamos agua.", ("agua",), "water"),
    "en": ("Good morning, we need water.", ("water",), "water"),
    "qu": ("Allin punchaw, yakuta munanchik.", ("yaku",), "water"),
    "ht": ("Timoun yo ale lekòl chak maten.", ("timoun", "lekol"), "school"),
    "na": ("Atl.", ("atl",), "water"),
}
EXPECTED = {
    "water": {"es": ("agua",), "en": ("water",), "qu": ("yaku",), "ht": ("dlo",)},
    "school": {"es": ("escuela",), "en": ("school",), "qu": ("yachay",)},
}

def plain(text):
    """Lowercase without accents or spaces: MMS may split a word that it recognized."""
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c) and not c.isspace())

def rejects(call):
    try:
        call()
    except ValueError:
        return True
    return False

def audio_ok(wave, rate):
    wave = np.asarray(wave)
    return rate > 0 and wave.size > rate / 10 and np.isfinite(wave).all() and np.max(np.abs(wave)) > 0.001

def main():
    report = []
    recognizer = None
    translator = Translation()
    voice = SelectedVoice()
    voice.select("Ryan")
    for source in LANGUAGES:
        for target in LANGUAGES:
            if source == target:
                continue
            row = {"source": source, "target": target, "asr": "not_run", "translation": "not_run", "tts": "not_run"}
            report.append(row)
            start = perf_counter()
            row["required"] = source in CORE or target in CORE
            if source in UNSUPPORTED or target in UNSUPPORTED:
                missing = source if source in UNSUPPORTED else target
                row["required"] = True
                rejected = (rejects(lambda: translator.translate(FIXTURES[source][0], source, target))
                            and rejects(lambda: voice.synthesize(FIXTURES[missing][0], missing)))
                row["result"] = "unsupported" if rejected else "fail"
                continue
            try:
                torch.manual_seed(SEED)
                phrase, source_words, topic = FIXTURES[source]
                target_words = EXPECTED[topic][target]
                # Test text translation and target speech independently of source ASR.
                try:
                    translated = translator.translate(phrase, source, target)
                    row['text_translation'] = translated
                    assert all(w in translated.lower() for w in target_words), 'Text translation fixture mismatch'
                    row['text_translation_status'] = 'pass'
                    wave, sample_rate = voice.synthesize(translated, target)
                    assert audio_ok(wave, sample_rate), 'Invalid target waveform'
                    row['independent_tts'] = 'pass'
                except Exception as exc:
                    row['independent_error'] = repr(exc)
                torch.manual_seed(SEED)
                signal, rate = voice.synthesize(phrase, source)
                assert audio_ok(signal, rate), "Invalid input TTS waveform"
                g = gcd(int(rate), 16000)
                if recognizer is None:
                    recognizer = Recognition()
                recognizer.language = source
                text, detected = recognizer.transcribe(resample_poly(signal, 16000//g, int(rate)//g))
                row["recognized"] = text
                assert detected == source and all(w in plain(text) for w in source_words), "ASR fixture mismatch"
                row["asr"] = "pass"
                result = translator.translate(text, source, target)
                row["translated"] = result
                assert all(w in result.lower() for w in target_words), "Translation fixture mismatch"
                row["translation"] = "pass"
                output, out_rate = voice.synthesize(result, target)
                assert audio_ok(output, out_rate), "Invalid target TTS waveform"
                row["tts"] = "pass"
                row["result"] = "pass"
            except Exception as e:
                row["result"] = "fail"
                row["error"] = repr(e)
            row["seconds"] = round(perf_counter()-start, 3)
    Path("functional-audio-results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    for row in report:
        print(row["source"], "->", row["target"], row["result"], "" if row["required"] else "(not required)")
    return 1 if any(row["required"] and row["result"] == "fail" for row in report) else 0

if __name__ == "__main__":
    raise SystemExit(main())
