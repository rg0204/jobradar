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


def test_sarvam_request(monkeypatch, tmp_path):
    import base64
    sent = {}

    class Resp:
        status_code = 200

        def json(self):
            return {"request_id": "r", "audios": [base64.b64encode(b"ID3fake").decode()]}

    def post(url, headers, json, timeout):
        sent.update(url=url, headers=headers, json=json)
        return Resp()

    monkeypatch.setenv("SARVAM_API_KEY", "k")
    monkeypatch.setattr(tts.requests, "post", post)
    out = tts.synthesize("राजस्थान वालों", tmp_path / "voice.mp3", voice="ritu_hi_reels", rate=1.1, provider="sarvam")
    assert out.read_bytes() == b"ID3fake"
    assert sent["url"] == "https://api.sarvam.ai/text-to-speech"
    assert sent["headers"] == {"api-subscription-key": "k"}
    body = sent["json"]
    assert body["model"] == "bulbul:v4-flash" and body["speaker"] == "ritu_hi_reels"
    assert body["language_code"] == "hi-IN" and body["pace"] == 1.1 and body["output_audio_codec"] == "mp3"


def test_sarvam_skipped_without_key(monkeypatch, tmp_path):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    assert tts.synthesize("x", tmp_path / "v.mp3", provider="sarvam") is None


def test_env_file_ignores_comments(monkeypatch, tmp_path):
    from jobradar import __main__ as cli
    env = tmp_path / ".env"
    env.write_text("# note\nSARVAM_API_KEY=          # voice_provider: sarvam\nIG_USER_ID=123  # my id\nEMPTY=\n")
    for k in ("SARVAM_API_KEY", "IG_USER_ID", "EMPTY"):
        monkeypatch.delenv(k, raising=False)
    cli.load_env(env)
    import os
    assert "SARVAM_API_KEY" not in os.environ and "EMPTY" not in os.environ
    assert os.environ["IG_USER_ID"] == "123"


def test_maya_runs_worker_in_voice_env(monkeypatch, tmp_path):
    py = tmp_path / "python"
    py.write_text("")
    calls = []
    monkeypatch.setenv("MAYA_PYTHON", str(py))
    monkeypatch.delenv("MAYA_LANG", raising=False)
    monkeypatch.setattr(tts.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    out = tts.synthesize("राजस्थान वालों", tmp_path / "voice.mp3", voice="Charvi", provider="maya")
    assert out == tmp_path / "voice.wav"
    assert (tmp_path / "voice.txt").read_text(encoding="utf-8") == "राजस्थान वालों"
    cmd = calls[0]
    assert cmd[0] == str(py) and cmd[1].endswith("maya_worker.py")
    assert cmd[2:] == [str(tmp_path / "voice.txt"), str(tmp_path / "voice.wav"), "Charvi", "hi"]


def test_maya_skipped_without_voice_env(monkeypatch, tmp_path):
    monkeypatch.setenv("MAYA_PYTHON", str(tmp_path / "missing" / "python"))
    assert tts.synthesize("x", tmp_path / "v.mp3", voice="Charvi", provider="maya") is None
