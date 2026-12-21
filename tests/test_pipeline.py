import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from jobradar import collect, db, produce, rank, script, tag

FIX = Path(__file__).parent / "fixtures"


def test_parse_rss_skips_items_without_link():
    jobs = collect.parse_rss((FIX / "feed.xml").read_text(), {"name": "feed", "kind": "govt"})
    assert len(jobs) == 1
    assert jobs[0]["title"] == "SSC GD Constable Recruitment 2027"
    assert jobs[0]["summary"] == "10th pass. 39000 posts"


def test_parse_html_filters_dedupes_and_resolves_links():
    src = {"name": "page", "url": "https://site.gov.in/jobs/", "link_selector": "a",
           "include_keywords": ["recruitment", "walk-in"]}
    jobs = [j for j in collect.parse_html((FIX / "page.html").read_text(), src)
            if collect.keep(j, src, date(2026, 12, 21))]
    assert [j["url"] for j in jobs] == ["https://site.gov.in/notice/1.pdf", "https://other.example/x"]


@pytest.mark.parametrize("text,expected", [
    ("Last date to apply: 15/01/2027", date(2027, 1, 15)),
    ("Closing date 5-2-27", date(2027, 2, 5)),
    ("Apply before 10 January 2027", date(2027, 1, 10)),
    ("last date: March 3, 2027", date(2027, 3, 3)),
    ("अंतिम तिथि 20.01.2027", date(2027, 1, 20)),
    ("Exam on 15/01/2027", None),
])
def test_last_date(text, expected):
    assert tag.find_last_date(text) == expected


def test_tagging():
    t = tag.tag_job({"title": "NTPC Contract Technician", "summary":
                     "Diploma holders. Salary Rs 25,000 - Rs 30,000. 150 posts. Last date 10 January 2027"})
    assert t["qualifications"] == ["Diploma"]
    assert t["salary"] == "₹25,000 - ₹30,000"
    assert t["job_type"] == "contract"
    assert t["vacancies"] == 150
    assert t["last_date"] == "2027-01-10"


def test_no_false_engineer_from_the_word_be():
    assert "Engineer" not in tag.find_qualifications("Candidates must be 18 years old, 10th pass")


def test_states():
    assert tag.find_states("UPSSSC Junior Assistant") == ["Uttar Pradesh"]
    assert tag.find_states("RRB NTPC recruitment") == ["All India"]
    assert "Bihar" in tag.find_states("Bihar Anganwadi Bharti")


def test_score_drops_expired_and_prefers_matches():
    aud = {"qualifications": ["12th"], "job_types": ["govt"]}
    today = date(2027, 1, 1)
    base = {"title": "x", "qualifications": ["12th"], "job_type": "govt", "fetched_at": "2027-01-01T00:00:00"}
    assert rank.score_job({**base, "last_date": "2026-12-30"}, aud, [], today) == -1
    good = rank.score_job({**base, "last_date": "2027-01-10"}, aud, [], today)
    other = rank.score_job({**base, "qualifications": ["Engineer"], "last_date": "2027-01-10"}, aud, [], today)
    assert good > other


def _load_sample(conn):
    collect.import_csv(conn, FIX / "sample_jobs.csv")
    for j in db.all_jobs(conn):
        db.update_job(conn, j["id"], **tag.tag_job(j))
    for j in db.all_jobs(conn):
        db.update_job(conn, j["id"], score=rank.score_job(
            j, {"qualifications": ["10th", "12th", "ITI"], "job_types": ["govt", "psu"]}, ["railway"],
            today=date(2027, 1, 1)))


def test_pick_and_template_script(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    _load_sample(conn)
    theme, jobs = rank.pick_reel_jobs(db.all_jobs(conn), 5, today=date(2027, 1, 1))
    assert theme == "12th" and 1 <= len(jobs) <= 5
    data = script.write_script(theme, jobs)  # no API key in tests: template path
    assert data["written_by"] == "template"
    assert len(data["slides"]) == len(jobs)
    for j in jobs:
        assert j["url"] in data["caption"]  # links come from code, not the model


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_render_reel(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    _load_sample(conn)
    theme, jobs = rank.pick_reel_jobs(db.all_jobs(conn), 3, today=date(2027, 1, 1))
    video = produce.render_reel(script.write_script(theme, jobs), tmp_path / "reel")
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
                            "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout
    assert "video,1080,1920" in probe and "audio" in probe
