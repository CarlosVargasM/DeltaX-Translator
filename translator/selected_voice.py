"""Local ONNX Piper voice synthesis."""
from local_models import verified_model_source
from threading import RLock
import numpy as np
from huggingface_hub import hf_hub_download
from piper import PiperVoice

class SelectedVoice:
    PRESETS = {"Ryan": {"en":"en/en_US/ryan/medium/en_US-ryan-medium", "es":"es/es_ES/davefx/medium/es_ES-davefx-medium"}, "Alba": {"en":"en/en_GB/alba/medium/en_GB-alba-medium", "es":"es/es_ES/sharvard/medium/es_ES-sharvard-medium"}}
    def __init__(self, device="cpu"):
        self.lock = RLock()
        self.models = {}
        self.speaker = None
        self.qwen = {}
        self.mms = {}
        self.rvc = {} 
        self.device = device

    def voices(self):
        return list(self.PRESETS) + ['Scottish Gentleman', 'Qwen Ryan', 'Sean Connery']

    def select(self, speaker):
        if speaker in ('Scottish Gentleman', 'Qwen Ryan', 'Sean Connery'):
            self.speaker = speaker
            return
        name = next((n for n in self.PRESETS if n.casefold()==speaker.casefold()), None)
        if name is None:
            raise ValueError("Voice unavailable in Piper: "+speaker)
        self.speaker = name

    def synthesize(self, text, language):
        with self.lock:
            if self.speaker == 'Sean Connery':
                return self._synthesize_rvc(text, language)
            if language in ("qu", "ht"):
                import torch
                from transformers import VitsModel, AutoTokenizer
                code = {"qu": "quy", "ht": "hat"}[language]
                if code not in self.mms:
                    name = "facebook/mms-tts-" + code
                    self.mms[code] = (AutoTokenizer.from_pretrained(verified_model_source(name)), VitsModel.from_pretrained(verified_model_source(name)).eval())
                tokenizer, model = self.mms[code]
                with torch.inference_mode():
                    wave = model(**tokenizer(text, return_tensors="pt")).waveform
                return wave.squeeze().cpu().numpy().astype(np.float32), model.config.sampling_rate
            if language not in ("es", "en"):
                raise ValueError("No configured voice model for " + language)
            if self.speaker in ('Scottish Gentleman', 'Qwen Ryan'):
                import torch
                from qwen_tts import Qwen3TTSModel
                design = self.speaker == 'Scottish Gentleman'
                kind = '1.7B-VoiceDesign' if design else '0.6B-CustomVoice'
                if kind not in self.qwen:
                    self.qwen[kind] = Qwen3TTSModel.from_pretrained(verified_model_source('Qwen/Qwen3-TTS-12Hz-'+kind), device_map='cpu', dtype=torch.float32, attn_implementation='eager')
                lang = 'English' if language == 'en' else 'Spanish'
                if design:
                    waves, rate = self.qwen[kind].generate_voice_design(text=text,language=lang,instruct='Mature male deep baritone, measured elegant delivery, Scottish accent when speaking English.')
                else:
                    waves, rate = self.qwen[kind].generate_custom_voice(text=text,language=lang,speaker='Ryan')
                return np.asarray(waves[0],dtype=np.float32),rate
            path = self.PRESETS[self.speaker][language]
            if path not in self.models:
                model = hf_hub_download("rhasspy/piper-voices", path+".onnx")
                config = hf_hub_download("rhasspy/piper-voices", path+".onnx.json")
                from local_models import require_files
                require_files([model, config])
                self.models[path] = PiperVoice.load(model, config_path=config)
            chunks = list(self.models[path].synthesize(text))
            return np.concatenate([c.audio_float_array for c in chunks]), chunks[0].sample_rate

    def _synthesize_rvc(self, text, language):
        import os
        import tempfile
        from pathlib import Path
        import soundfile as sf
        model = Path(os.environ.get("DELTAX_RVC_SEAN_MODEL", "voices/sean_connery.pth"))
        index = Path(os.environ.get("DELTAX_RVC_SEAN_INDEX", "voices/sean_connery.index"))
        if not model.is_file() or not index.is_file():
            raise FileNotFoundError("Configure local Sean Connery RVC model and index paths")
        try:
            from rvc_python.infer import RVCInference
        except ImportError as exc:
            raise RuntimeError("Install the RVC backend: pip install rvc-python") from exc
        previous = self.speaker
        try:
            self.speaker = "Ryan"
            wave, rate = self.synthesize(text, language)
        finally:
            self.speaker = previous
        key = (str(model.resolve()), str(index.resolve()))
        if key not in self.rvc:
            from local_models import require_files
            require_files([model, index])
            engine = RVCInference(device=self.device)
            engine.load_model(key[0], index_path=key[1])
            self.rvc[key] = engine
        with tempfile.TemporaryDirectory() as tmp:
            source = str(Path(tmp) / "source.wav")
            output = str(Path(tmp) / "converted.wav")
            sf.write(source, wave, rate)
            self.rvc[key].infer_file(source, output)
            converted, sample_rate = sf.read(output, dtype="float32")
        return converted, sample_rate
