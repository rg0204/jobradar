"""Voiceover. Four providers, chosen per channel with reel.voice_provider:

  macos  - the Mac's built-in `say` voices. Free, no key, works offline.
           Lekha is a female Hindi voice: give her Hindi in Devanagari (reel.voice_style: hindi).
           More voices: System Settings > Accessibility > Spoken Content > System voice > Manage Voices.
  google - Google Cloud Text-to-Speech (natural Hindi voices, free monthly tier).
           Needs GOOGLE_TTS_API_KEY.
  maya   - Maya 2 Native (Maya Research), a local Indian voice model run through mlx-audio on an
           Apple-silicon Mac. Free, no key, offline once downloaded. Female voices: Charvi (young,
           upbeat), Ahana, Jahnavi, Vaidehi, Malini. Needs a Python environment with mlx-audio:
           MAYA_PYTHON (default ~/AI/voice-env/bin/python). Language: MAYA_LANG (default hi).
           Maya 2 speaks at a fixed speed, so voice_rate is ignored; use punctuation for pauses.
  sarvam - Sarvam AI Bulbul (Indian voices, very good with Hindi-English mixed speech).
           Needs SARVAM_API_KEY. Sarvam advises writing Hindi words in Hindi script, so use
           voice_style: hindi (English words like exam names can stay in English letters).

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


MAYA_WORKER = Path(__file__).with_name("maya_worker.py")


def synthesize_maya(text: str, out_path: Path, voice: str = "Charvi", rate=None) -> Path | None:
    python = Path(os.path.expanduser(os.environ.get("MAYA_PYTHON", "~/AI/voice-env/bin/python")))
    if not python.exists():
        print(f"  voiceover skipped: no Python with mlx-audio at {python} (set MAYA_PYTHON)")
        return None
    out = out_path.with_suffix(".wav")
    text_file = out_path.with_suffix(".txt")
    text_file.write_text(text, encoding="utf-8")
    lang = os.environ.get("MAYA_LANG", "hi")
    subprocess.run([str(python), str(MAYA_WORKER), str(text_file), str(out), voice, lang],
                   check=True, capture_output=True, text=True, timeout=600)
    return out


SARVAM_URL = "https://api.sarvam.ai/text-to-speech"
SARVAM_MODEL = "bulbul:v4-flash"  # latest Bulbul; voices are named <name>_<language>_<style>


def synthesize_sarvam(text: str, out_path: Path, voice: str = "ritu_hi_reels", rate: float | None = None) -> Path | None:
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        print("  voiceover skipped: set SARVAM_API_KEY (voice_provider: sarvam)")
        return None
    body = {
        "text": text[:2500],              # API limit per request
        "language_code": "hi-IN",
        "speaker": voice,
        "model": SARVAM_MODEL,
        "pace": rate or 1.0,              # 0.5 to 2.0
        "enable_preprocessing": True,     # reads numbers and dates naturally
        "speech_sample_rate": 24000,
        "output_audio_codec": "mp3",
    }
    resp = requests.post(SARVAM_URL, headers={"api-subscription-key": key}, json=body, timeout=90)
    if resp.status_code >= 400:
        raise RuntimeError(f"Sarvam {resp.status_code}: {resp.text[:300]}")
    out = out_path.with_suffix(".mp3")
    out.write_bytes(b"".join(base64.b64decode(a) for a in resp.json()["audios"]))
    return out


PROVIDERS = {"macos": synthesize_macos, "google": synthesize_google, "sarvam": synthesize_sarvam,
             "maya": synthesize_maya}


def synthesize(text: str, out_path: Path, voice: str = "hi-IN-Neural2-A", rate=None,
               provider: str = "google") -> Path | None:
    if provider == "none":
        return None
    if provider not in PROVIDERS:
        raise ValueError(f"voice_provider must be one of {list(PROVIDERS)}")
    return PROVIDERS[provider](text, out_path, voice, rate)
