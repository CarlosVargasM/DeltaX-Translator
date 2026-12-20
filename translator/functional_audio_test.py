"""Exercise production ASR, translation and Piper on generated spoken fixtures.
No physical audio device required. Reports unsupported directions separately.
"""
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.signal import resample_poly
from math import gcd
from recognition import Recognition
from translation import Translation
from selected_voice import SelectedVoice

LANGUAGES = ("es", "en", "qu", "na", "ht")
CORE = ("es", "en")
FIXTURES = {
    "es": ("Buenos días, necesitamos agua.", ("agua",), ("water",)),
    "en": ("Good morning, we need water.", ("water",), ("agua",)),
    "qu": ("Yaku munanchik.", ("yaku",), ()),
    "ht": ("Nou bezwen dlo.", ("dlo",), ()),
    "na": ("Atl.", ("atl",), ()),
}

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
            try:
                phrase, source_words, _ = FIXTURES[source]
                target_words = FIXTURES[target][1]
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
                signal, rate = voice.synthesize(phrase, source)
                assert audio_ok(signal, rate), "Invalid input TTS waveform"
                g = gcd(int(rate), 16000)
                if recognizer is None:
                    recognizer = Recognition()
                recognizer.language = source
                text, detected = recognizer.transcribe(resample_poly(signal, 16000//g, int(rate)//g))
                row["recognized"] = text
                assert detected == source and all(w in text.lower() for w in source_words), "ASR fixture mismatch"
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
    return 1 if any(row["result"] != "pass" for row in report) else 0

if __name__ == "__main__":
    raise SystemExit(main())
