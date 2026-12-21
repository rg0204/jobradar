import io
import shutil
import subprocess

import pytest
from PIL import Image, ImageDraw

from jobradar import produce, snapshot, updates
from tests.test_updates import TODAY, load


def fake_pdf() -> bytes:
    page = Image.new("RGB", (850, 1100), "white")
    ImageDraw.Draw(page).rectangle([40, 40, 810, 160], fill="navy")
    buf = io.BytesIO()
    page.save(buf, format="PDF")
    return buf.getvalue()


def test_pdf_top_and_card():
    top = snapshot.render_pdf_top(fake_pdf(), width=1000, keep=0.4)
    assert top.width == 1000 and abs(top.height - 1294 * 0.4) < 20
    card = snapshot.card(top, *produce.NOTICE_BOX)
    assert card.mode == "RGBA" and card.width <= produce.NOTICE_BOX[0] + 120


def test_update_slides_get_their_own_colours_and_room_for_the_notice(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    data = updates.write_script("Rajasthan", updates.pick(conn, 4, 7, today=TODAY), "hinglish")
    notice = snapshot.card(snapshot.render_pdf_top(fake_pdf()), *produce.NOTICE_BOX)
    pos = {}
    imgs = produce.render_slides(data, {"arch": True}, {1: notice}, pos)
    assert 1 in pos and 2 not in pos
    x, y = pos[1]
    assert 0 <= x and y + notice.height < produce.BOTTOM  # fits above Instagram's caption area
    # different update types get different backgrounds
    corners = {imgs[i].getpixel((5, 5)) for i in range(1, len(imgs) - 1)}
    assert len(corners) > 1


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_animated_reel_with_notice(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    data = updates.write_script("Rajasthan", updates.pick(conn, 2, 7, today=TODAY), "hinglish")

    def fake_snapshot(url, out_png, max_w, max_h):
        snapshot.card(snapshot.render_pdf_top(fake_pdf()), max_w, max_h).save(out_png)
        return out_png

    monkeypatch.setattr(snapshot, "notice_snapshot", fake_snapshot)
    video = produce.render_reel(data, tmp_path / "reel", {"arch": True}, voice_provider="none")
    assert (tmp_path / "reel" / "notice_01.png").exists()
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                            "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout
    assert "video,1080,1920" in probe and "audio" in probe
    duration = float(probe.strip().splitlines()[-1])
    expected = sum(produce.slide_durations(2, None, data)) + produce.XFADE
    assert abs(duration - expected) < 0.5


def test_fit_line_always_fits_one_line():
    from PIL import ImageDraw as D
    draw = D.Draw(Image.new("RGB", (10, 10)))
    f = produce.font(40)
    text = "Result Preamble and Cutoff Marks (Qualified for Mains) for Raj. State And Sub. Services Exam"
    line = produce.fit_line(draw, text, f, 860)
    assert line.endswith("…") and draw.textlength(line, font=f) <= 860
    assert produce.fit_line(draw, "Short", f, 860) == "Short"


def test_card_lines_and_stickers_become_layers(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    data = updates.write_script("Rajasthan", updates.pick(conn, 2, 7, today=TODAY), "hinglish", today=TODAY)
    layered = {}
    base = produce.render_slides(data, {"arch": True}, layered=layered)
    full = produce.render_slides(data, {"arch": True})
    assert set(layered) == {1, 2}
    kinds = [k for k, _ in layered[1].items]
    assert kinds.count("line") >= 1 and kinds[-1] in ("line", "sticker")
    # lines are left off the base image and drawn when not animated
    assert base[1].tobytes() != full[1].tobytes()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_reel_audio_is_loud_and_has_music(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    data = updates.write_script("Rajasthan", updates.pick(conn, 2, 7, today=TODAY), "hinglish", today=TODAY)
    video = produce.render_reel(data, tmp_path / "reel", {"arch": True}, voice_provider="none", music="builtin")
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    lufs = float(out.split("I:")[-1].split("LUFS")[0])
    assert -17 < lufs < -11  # close to Instagram's -14
