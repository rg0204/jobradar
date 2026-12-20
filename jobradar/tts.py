"""Voiceover via Google Cloud Text-to-Speech (good Hindi voices, free monthly tier).

Optional: with no GOOGLE_TTS_API_KEY the reel has no voice, only text + music.
To use another provider (ElevenLabs, Sarvam, Azure), replace synthesize().
"""
import base64
import os
from pathlib import Path

import requests

URL = "https://texttospeech.googleapis.com/v1/text:synthesize"


def synthesize(text: str, out_path: Path, voice: str = "hi-IN-Neural2-A", rate: float = 1.05) -> Path | None:
    key = os.environ.get("GOOGLE_TTS_API_KEY")
    if not key:
        return None
    body = {
        "input": {"text": text},
        "voice": {"languageCode": voice[:5], "name": voice},
        "audioConfig": {"audioEncoding": "MP3", "speakingRate": rate},
    }
    resp = requests.post(URL, params={"key": key}, json=body, timeout=60)
    resp.raise_for_status()
    out_path.write_bytes(base64.b64decode(resp.json()["audioContent"]))
    return out_path
