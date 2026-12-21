from pathlib import Path

from jobradar import tts, updates
from tests.test_updates import TODAY, load


def test_macos_voice_calls_say(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(tts.shutil, "which", lambda name: "/usr/bin/say")
    monkeypatch.setattr(tts.subprocess, "run", lambda cmd, check: calls.append(cmd))
    out = tts.synthesize("नमस्ते", tmp_path / "voice.mp3", voice="Lekha", rate=170, provider="macos")
    assert out == tmp_path / "voice.aiff"
    assert calls == [["say", "-v", "Lekha", "-o", str(tmp_path / "voice.aiff"), "-r", "170", "नमस्ते"]]


def test_macos_voice_skipped_without_say(monkeypatch, tmp_path):
    monkeypatch.setattr(tts.shutil, "which", lambda name: None)
    assert tts.synthesize("x", tmp_path / "v.mp3", provider="macos") is None


def test_google_voice_needs_key(monkeypatch, tmp_path):
    monkeypatch.delenv("GOOGLE_TTS_API_KEY", raising=False)
    assert tts.synthesize("x", tmp_path / "v.mp3", provider="google") is None


def test_updates_spoken_in_hindi_while_slides_stay_hinglish(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    items = updates.pick(conn, 4, 7, today=TODAY)
    data = updates.write_script("Rajasthan", items, "hinglish", voice_style="hindi")
    assert data["voiceover"].startswith("राजस्थान वालों, इस हफ्ते के 4 ज़रूरी एग्ज़ाम अपडेट।")
    assert "फॉलो करो" in data["voiceover"]
    assert data["hook"].startswith("Rajasthan exam updates")  # screen text unchanged
    for u in items:
        assert u["exam"] in data["voiceover"]
