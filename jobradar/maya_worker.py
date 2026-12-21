"""Runs inside the Python environment that has mlx-audio (e.g. ~/AI/voice-env), not JobRadar's own.

Usage: <voice-env python> maya_worker.py TEXT_FILE OUT_WAV VOICE LANG
Kept standalone (no jobradar imports) so it works in that environment.
"""
import sys
from pathlib import Path

from mlx_audio.audio_io import write
from mlx_audio.tts.utils import load

MODEL = "maya-research/maya2-native"

text_file, out_wav, voice, lang = sys.argv[1:5]
text = Path(text_file).read_text(encoding="utf-8").strip()
model = load(MODEL)
result = next(model.generate(text, voice=voice, lang_code=lang))
write(out_wav, result.audio, result.sample_rate)
print(f"{len(result.audio) / result.sample_rate:.1f}s")
