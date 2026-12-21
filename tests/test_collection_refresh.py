from datetime import date, timedelta

import pytest
import requests

from jobradar import collect, db, tag


TODAY = date(2026, 12, 21)
SOURCE = {"name": "Board", "type": "html", "url": "https://board.example/notices/",
          "link_selector": "a", "fetch_detail": True}
NOTICE = '<a href="exam.pdf">Technician Recruitment</a>'


def test_retry_interrupted_detail_and_recheck_still_listed_notice(monkeypatch):
    conn = db.connect(":memory:")
    monkeypatch.setattr(collect, "fetch", lambda url: NOTICE)
    outcomes = iter([None, "Diploma. Last date 31/12/2026", "Diploma. Last date 15/01/2027"])
    calls = []

    def read_detail(url):
        calls.append(url)
        text = next(outcomes)
        if text is None:
            raise TimeoutError()
        return text

    monkeypatch.setattr(collect, "detail_text", read_detail)
    assert collect.collect_source(conn, SOURCE, 0, TODAY) == 1
    job, = db.all_jobs(conn)
    db.update_job(conn, job["id"], **tag.tag_job(job))
    assert collect.collect_source(conn, SOURCE, 0, TODAY) == 0
    job, = db.all_jobs(conn)
    assert job["job_type"] is None  # eligible for the next normal tag pass
    assert tag.tag_job(job)["last_date"] == "2026-12-31"
    db.update_job(conn, job["id"], **tag.tag_job(job), score=5)
    collect.collect_source(conn, SOURCE, 0, TODAY + timedelta(days=1))
    assert len(calls) == 2
    collect.collect_source(conn, SOURCE, 0, TODAY + timedelta(days=7))
    job, = db.all_jobs(conn)
    assert job["last_date"] is None and job["score"] == 0
    assert tag.tag_job(job)["last_date"] == "2027-01-15"
    assert len(calls) == 3
    db.update_job(conn, job["id"], used_in_reel=1)
    collect.collect_source(conn, SOURCE, 0, TODAY + timedelta(days=14))
    assert len(calls) == 3


def test_changed_listing_invalidates_stale_deadline_even_if_new_pdf_is_empty(monkeypatch):
    conn = db.connect(":memory:")
    pages = iter([NOTICE, NOTICE.replace("Technician Recruitment", "Revised Technician Recruitment")])
    details = iter(["Last date 31/12/2026", ""])
    monkeypatch.setattr(collect, "fetch", lambda url: next(pages))
    monkeypatch.setattr(collect, "detail_text", lambda url: next(details))
    collect.collect_source(conn, SOURCE, 0, TODAY)
    job, = db.all_jobs(conn)
    db.update_job(conn, job["id"], **tag.tag_job(job), score=7)
    collect.collect_source(conn, SOURCE, 0, TODAY)
    job, = db.all_jobs(conn)
    assert job["title"] == "Revised Technician Recruitment"
    assert job["last_date"] is None and job["score"] == 0 and not job["summary"]


def test_standard_rss_date_and_atom_notice_url():
    rss = """<rss><channel><item><title>Old</title><link>notice</link>
    <pubDate>Mon, 30 Nov 26 17:54:20 GMT</pubDate></item></channel></rss>"""
    job, = collect.parse_rss(rss, SOURCE)
    assert not collect.keep(job, {**SOURCE, "max_age_days": 7}, TODAY)
    atom = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Exam</title>
    <link rel="self" href="api/305"/><link rel="alternate" href="notice/305"/>
    <updated>2026-12-20T09:00:00Z</updated></entry></feed>"""
    job, = collect.parse_rss(atom, SOURCE)
    assert job["url"] == "https://board.example/notices/notice/305" and job["published"] == "2026-12-20"


def test_unavailable_robots_rules_defer_collection(monkeypatch):
    statuses = iter([429, 403])
    requests_made = []

    def get(url, timeout):
        requests_made.append(url)
        response = requests.Response()
        response.status_code = next(statuses)
        return response

    monkeypatch.setattr(collect, "_robots", {})
    monkeypatch.setattr(collect._session, "get", get)
    with pytest.raises(requests.HTTPError):
        collect.fetch(SOURCE["url"])
    with pytest.raises(PermissionError):
        collect.fetch(SOURCE["url"])
    assert requests_made == ["https://board.example/robots.txt"] * 2
