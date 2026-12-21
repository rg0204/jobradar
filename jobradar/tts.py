"""Voiceover. Two providers, chosen per channel with reel.voice_provider:

  macos  - the Mac's built-in `say` voices. Free, no key, works offline.
           Lekha is a female Hindi voice: give her Hindi in Devanagari (reel.voice_style: hindi).
           More voices: System Settings > Accessibility > Spoken Content > System voice > Manage Voices.
  google - Google Cloud Text-to-Speech (natural Hindi voices, free monthly tier).
           Needs GOOGLE_TTS_API_KEY.

If the provider is unavailable, the reel is made without a voice (text + music only).
"""
import base64
import os
import shutil
import subprocess
from pathlib import Path

import requests

GOOGLE_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"


def synthesize_macos(text: str, out_path: Path, voice: str = "Lekha", rate: int | None = None) -> Path | None:
    if not shutil.which("say"):
        print("  voiceover skipped: macOS `say` not found (voice_provider: macos works on a Mac only)")
        return None
    out = out_path.with_suffix(".aiff")
    cmd = ["say", "-v", voice, "-o", str(out)]
    if rate:
        cmd += ["-r", str(int(rate))]  # words per minute; ~170 is a calm, clear pace
    subprocess.run(cmd + [text], check=True)
    return out


def synthesize_google(text: str, out_path: Path, voice: str = "hi-IN-Neural2-A", rate: float | None = None) -> Path | None:
    key = os.environ.get("GOOGLE_TTS_API_KEY")
    if not key:
        return None
    body = {
        "input": {"text": text},
        "voice": {"languageCode": voice[:5], "name": voice},
        "audioConfig": {"audioEncoding": "MP3", "speakingRate": rate or 1.05},
    }
    resp = requests.post(GOOGLE_URL, params={"key": key}, json=body, timeout=60)
    resp.raise_for_status()
    out = out_path.with_suffix(".mp3")
    out.write_bytes(base64.b64decode(resp.json()["audioContent"]))
    return out


PROVIDERS = {"macos": synthesize_macos, "google": synthesize_google}


def synthesize(text: str, out_path: Path, voice: str = "hi-IN-Neural2-A", rate=None,
               provider: str = "google") -> Path | None:
    if provider not in PROVIDERS:
        raise ValueError(f"voice_provider must be one of {list(PROVIDERS)}")
    return PROVIDERS[provider](text, out_path, voice, rate)
