from pathlib import Path
from mlx_audio.stt.utils import load_model
vo = Path(__file__).resolve().parents[1] / "public" / "vo"
m = load_model("mlx-community/whisper-small-mlx")
from transformers import WhisperProcessor
m._processor = WhisperProcessor.from_pretrained("openai/whisper-small")
for i in ["hook1","hook2","crpf1","crpf2","crpf3","form","big","up1","up2","up3","up4","cta1","cta2"]:
    r = m.generate(str(vo / f"{i}.wav"), language="hi")
    print(i, r.text.strip())
