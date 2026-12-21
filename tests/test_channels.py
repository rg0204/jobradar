from datetime import date

from jobradar import __main__ as cli
from jobradar import collect, db, produce, rank, script, tag
from tests.test_pipeline import FIX


def _load(conn):
    collect.import_csv(conn, FIX / "sample_rajasthan.csv")
    for j in db.all_jobs(conn):
        db.update_job(conn, j["id"], **tag.tag_job(j))
    for j in db.all_jobs(conn):
        db.update_job(conn, j["id"], score=rank.score_job(
            j, {"qualifications": ["10th", "12th", "ITI", "Graduate"], "states": ["Rajasthan"]}, [],
            today=date(2026, 12, 20)))


def test_state_pick_puts_state_jobs_before_all_india(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    _load(conn)
    theme, jobs = rank.pick_reel_jobs(db.all_jobs(conn), 4, state="Rajasthan", today=date(2026, 12, 20))
    assert theme == "Rajasthan"
    states = [j["states"] for j in jobs]
    assert states[-1] == ["All India"] and all("Rajasthan" in s for s in states[:-1])


def test_hinglish_template_is_roman_script(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    _load(conn)
    theme, jobs = rank.pick_reel_jobs(db.all_jobs(conn), 4, state="Rajasthan", today=date(2026, 12, 20))
    data = script.write_script(theme, jobs, "hinglish", is_state=True)
    text = data["hook"] + data["voiceover"] + " ".join(l for s in data["slides"] for l in s["lines"])
    assert not any("\u0900" <= ch <= "\u097f" for ch in text)  # no Devanagari
    assert data["hook"].startswith("Rajasthan walon")
    assert "rajasthanjobs" in data["caption"]
    assert [s["last_date"] for s in data["slides"]] == [j["last_date"] for j in jobs][::-1]  # countdown


def test_days_left_badge():
    today = date(2026, 12, 20)
    assert produce.days_left_text("2026-12-24", "hinglish", today) == ("Sirf 4 din baaki", True)
    assert produce.days_left_text("2027-01-05", "hinglish", today) == ("Sirf 16 din baaki", False)
    assert produce.days_left_text("2026-12-21", "hinglish", today) == ("Kal last day!", True)
    assert produce.days_left_text("2026-12-19", "hinglish", today) is None
    assert produce.days_left_text(None, "hindi", today) is None


def test_channel_settings_override_defaults():
    s = cli.load_settings("rajasthan")
    assert s["reel"]["style"] == "hinglish" and s["reel"]["state"] == "Rajasthan"
    assert s["design"]["arch"] is True
    assert s["collect"]["delay_seconds"] == 2  # kept from settings.yaml


def test_slides_render_for_both_styles(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    _load(conn)
    theme, jobs = rank.pick_reel_jobs(db.all_jobs(conn), 4, state="Rajasthan", today=date(2026, 12, 20))
    for style in ("hindi", "hinglish"):
        imgs = produce.render_slides(script.write_script(theme, jobs, style, is_state=True),
                                     cli.load_settings("rajasthan")["design"])
        assert len(imgs) == len(jobs) + 2 and imgs[0].size == (1080, 1920)


def test_job_reel_voice_in_hindi_with_hinglish_slides(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    _load(conn)
    theme, jobs = rank.pick_reel_jobs(db.all_jobs(conn), 4, state="Rajasthan", today=date(2026, 12, 20))
    data = script.write_script(theme, jobs, "hinglish", is_state=True, voice_style="hindi")
    assert data["voiceover"].startswith("राजस्थान")
    assert data["hook"].startswith("Rajasthan walon")
