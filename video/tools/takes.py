# Record several takes of one line and print what speech-to-text hears, to pick the clearest.
# Usage: ~/AI/voice-env/bin/python tools/takes.py NAME "Devanagari text" [count]
# Saves public/vo/takes/NAME_0.wav ... ; put the winner in PICK/LINES in tools/post.py.
import sys
from pathlib import Path
from mlx_audio.audio_io import write
from mlx_audio.tts.utils import load
from mlx_audio.stt.utils import load_model
from transformers import WhisperProcessor

name, text = sys.argv[1], sys.argv[2]
count = int(sys.argv[3]) if len(sys.argv) > 3 else 4
vo = Path(__file__).resolve().parents[1] / "public" / "vo" / "takes"
vo.mkdir(parents=True, exist_ok=True)
tts = load("maya-research/maya2-native")
stt = load_model("mlx-community/whisper-small-mlx")
stt._processor = WhisperProcessor.from_pretrained("openai/whisper-small")
for n in range(count):
    r = next(tts.generate(text, voice="Charvi", lang_code="hi"))
    f = vo / f"{name}_{n}.wav"
    write(str(f), r.audio, r.sample_rate)
    print("TAKE", name, n, f"{len(r.audio) / r.sample_rate:.1f}s", stt.generate(str(f), language="hi").text.strip(), flush=True)
