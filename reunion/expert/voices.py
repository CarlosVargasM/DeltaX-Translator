"""Tell voices apart on this computer. Nothing about the voice leaves it or is saved."""
import numpy as np

class Embedder:
    def __init__(self,model):
        import sherpa_onnx
        self.extractor=sherpa_onnx.SpeakerEmbeddingExtractor(sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(model),num_threads=1))
    def __call__(self,samples):
        s=self.extractor.create_stream()
        s.accept_waveform(16000,samples.astype(np.float32)/32768); s.input_finished()
        return np.array(self.extractor.compute(s),np.float32)

class Voices:
    """Number each voice as it appears. Doubtful or short phrases get None, never a guess."""
    def __init__(self,embed,same=.45,new=.32,shortest=1.2,to_create=2.0,longest=6.0):
        self.embed,self.same,self.new=embed,same,new
        self.shortest,self.to_create,self.longest=int(shortest*16000),int(to_create*16000),int(longest*16000)
        self.sums=[]
    def identify(self,samples):
        if len(samples)<self.shortest: return None
        v=self.embed(samples[:self.longest]); v=v/(np.linalg.norm(v) or 1)
        scores=[float(v@s/(np.linalg.norm(s) or 1)) for s in self.sums]
        best=int(np.argmax(scores)) if scores else None
        if best is not None and scores[best]>=self.same:
            if len(samples)>=self.to_create: self.sums[best]=self.sums[best]+v
            return best+1
        if (best is None or scores[best]<self.new) and len(samples)>=self.to_create:
            self.sums.append(v)
            return len(self.sums)
        return None
