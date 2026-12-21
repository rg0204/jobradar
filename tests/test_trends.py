from datetime import date, timedelta

import requests

from jobradar import __main__ as cli
from jobradar import db, rank, trends


def test_sources_keep_query_evidence_and_fall_back(monkeypatch):
    monkeypatch.setattr(trends, "trending_searches", lambda: ["Railway", "Singers"])
    monkeypatch.setattr(trends, "autocomplete", lambda _: ["railway apprentice job", "railway song jobs"])
    signals = trends.discover(["railway"], {"use_google_trends": True, "seeds": ["railway job"]})
    assert signals.terms["railway"] == {"Editorial watchlist": "railway", "Google Trends India": "Railway",
                                        "YouTube suggestion": "railway apprentice job"}
    assert "song" not in signals.terms and "job" not in signals.terms
    assert trends.matches("रेलवे-भर्ती", "रेलवे")
    assert not trends.matches("Investment banker", "bank")

    def unavailable(*args):
        raise requests.Timeout()

    monkeypatch.setattr(trends, "trending_searches", unavailable)
    monkeypatch.setattr(trends, "autocomplete", unavailable)
    degraded = trends.discover(["bank"], {"use_google_trends": True, "seeds": ["bank job"]})
    assert list(degraded.terms) == ["bank"] and len(degraded.warnings) == 2


def test_trends_feed_uses_india_queries_only(monkeypatch):
    class Response:
        content = b"<rss><channel><item><title>RSSB</title></item><item><title/></item></channel></rss>"

        def raise_for_status(self):
            pass

    def respond(url, params, timeout):
        assert url == trends.GOOGLE_TRENDS and params["geo"] == "IN"
        return Response()

    monkeypatch.setattr(requests, "get", respond)
    assert trends.trending_searches() == ["RSSB"]


def test_trends_cli_open_candidates_and_no_local_mutations(tmp_path, monkeypatch, capsys):
    def offline_only(*args, **kwargs):
        raise AssertionError("network call during offline search")

    monkeypatch.setattr(requests, "get", offline_only)
    path = tmp_path / "inventory.db"
    conn = db.connect(path)
    today = date.today()
    for suffix, lag, states, used in [
        ("eligible", 0, ["Rajasthan", "All India"], 0),
        ("expired", -1, ["Rajasthan"], 0),
        ("otherstate", 5, ["Bihar"], 0),
        ("used", 2, ["Rajasthan"], 1),
        ("undated", None, ["All India"], 0),
    ]:
        url = f"https://example.org/{suffix}"
        db.insert_job(conn, {"title": "Railway " + suffix, "source": "fixture", "url": url})
        db.update_job(conn, db.job_id(url), qualifications=["ITI"], states=states, score=10,
                      used_in_reel=used, last_date=(today + timedelta(days=lag)).isoformat() if lag is not None else None)
    before = db.all_jobs(conn)
    cli.main(["trends", "--db", str(path), "--channel", "rajasthan", "--offline"])
    report = capsys.readouterr().out
    assert "1 open, unused notice" in report
    assert "Editorial watchlist: railway" in report and "ITI openings" in report
    assert today.isoformat() in report and "https://example.org/eligible" in report
    assert all(word not in report for word in ["expired", "otherstate", "https://example.org/used", "undated"])
    assert db.all_jobs(conn) == before
    _, jobs = rank.pick_reel_jobs(before, state="Rajasthan", today=today)
    assert [job["title"] for job in jobs] == ["Railway eligible"]


def test_make_topic_rechecks_matches_without_fetching_or_calling_ai(tmp_path, monkeypatch, capsys):
    network_calls = []

    def unexpected(*args, **kwargs):
        network_calls.append(args)
        raise AssertionError("network request in offline make")

    monkeypatch.setenv("JOBRADAR_USE_CLAUDE", "1")
    monkeypatch.setattr(cli.script, "write_with_claude", unexpected)
    monkeypatch.setattr(requests, "get", unexpected)
    path = tmp_path / "jobs.db"
    conn = db.connect(path)
    for title, qual in [("Railway helper", "ITI"), ("Clerk", "12th"), ("Railway clerk", "12th")]:
        url = "https://example.org/" + title.replace(" ", "-")
        db.insert_job(conn, {"source": "fixture", "title": title, "url": url})
        db.update_job(conn, db.job_id(url), qualifications=[qual], states=["Rajasthan"],
                      job_type="govt", last_date=date.today().isoformat())
    calls = []

    def capture(_conn, theme, jobs, data, settings, channel):
        assert data["written_by"] == "template"
        assert settings["reel"]["voice_provider"] == "none"
        calls.append((theme, [j["title"] for j in jobs], data["hook"]))
        return 1, tmp_path / "reel.mp4"

    monkeypatch.setattr(cli, "save_draft", capture)
    args = ["--channel", "rajasthan", "--offline", "--db", str(path)]
    cli.main(["trends", *args])
    output = capsys.readouterr().out
    for topic in ("railway", "12th openings"):
        assert topic in output
        cli.main(["make", "--topic", topic, *args])
    assert calls[0][0] == "railway" and set(calls[0][1]) == {"Railway helper", "Railway clerk"}
    assert "railway" in calls[0][2]
    assert calls[1][0] == "12th openings" and set(calls[1][1]) == {"Clerk", "Railway clerk"}
    assert "12th pass" in calls[1][2]
    cli.main(["make", "--topic", "bank", *args])
    assert "No open, unused notices" in capsys.readouterr().out
    assert len(calls) == 2 and not network_calls
