import pytest

from jobradar import produce, script


def listings():
    return [
        {"title": "Railway Apprentice", "url": "https://example.test/rail", "states": ["All India"],
         "last_date": "2027-01-20", "qualifications": ["ITI"], "vacancies": 54},
        {"title": "Jaipur Clerk", "url": "https://example.test/clerk", "states": ["Rajasthan"],
         "last_date": "2027-01-05"},
    ]


def test_closing_role_in_hook_and_spoken_lead():
    data = script.write_script("Rajasthan", listings(), "hinglish", is_state=True, voice_style="hindi")
    for part in (data["deadline_spotlight"], data["voiceover"]):
        assert "Jaipur Clerk" in part
        assert "05/01/2027" in part
    # countdown: the listings arrive best first and are shown #n first, so the order is reversed
    assert data["slides"][-1]["location"] == "All India"
    assert data["slides"][-2]["location"] == "Rajasthan"
    assert data["slides"][-2]["lines"] == ["Qualification: Notification dekho", "Last date: 05/01/2027"]
    assert [s["rank"] for s in data["slides"]] == list(range(len(data["slides"]), 0, -1))


def test_generated_copy_keeps_the_same_facts(monkeypatch):
    jobs = listings()
    template = script.write_script("ITI", jobs)
    monkeypatch.setenv("JOBRADAR_USE_CLAUDE", "1")
    monkeypatch.setattr(script, "write_with_claude", lambda *args: script.ReelCopy(
        hook="Rewritten hook", voiceover="Some speech", caption_intro="Introduction", hashtags=[]))
    generated = script.write_script("ITI", jobs)
    assert generated["written_by"] == "claude"
    assert generated["hook"] == "Rewritten hook"
    assert generated["slides"] == template["slides"]
    assert generated["deadline_spotlight"] == template["deadline_spotlight"]


def test_dense_slides_get_more_time_even_with_short_audio():
    data = {"hook": "Today's notices", "slides": [
        {"headline": "Short notice", "lines": ["Type: ITI"]},
        {"headline": "Civil examination", "lines": ["Exam notice: " + " ".join(["word"] * 22)]},
    ]}
    short = produce.slide_durations(2, 3, data)
    assert short == produce.slide_durations(2, None, data)
    assert short[2] > short[1] >= 4.5
    long = produce.slide_durations(2, 42, data)
    assert long[2] > long[1]
    assert sum(long) == pytest.approx(42)


def test_board_identifier_survives_in_caption_and_role_leads_slide():
    title = "Advt. No. 06/2026-27 for Junior Accountant - 2026"
    data = script.write_script("Rajasthan", [{**listings()[0], "title": title}], "hinglish", is_state=True)
    assert data["slides"][0]["headline"] == "Junior Accountant - 2026"
    assert title in data["caption"]
    assert "Amended" in script.display_title("JEN 2026 - Amended Detailed Advertisement")


def test_long_caption_keeps_complete_links_and_deadlines():
    jobs = [{**job, "title": "Junior Assistant recruitment " * 70,
             "url": job["url"] + "a" * 600} for job in listings()]
    data = script.write_script("Rajasthan", jobs, "hinglish", is_state=True)
    assert len(data["caption"]) <= 2200
    for job in jobs:
        assert job["url"] in data["caption"]
        assert script.fmt_date(job["last_date"]) in data["caption"]


def test_oversized_required_links_explain_how_to_reduce_the_shortlist():
    jobs = [{**j, "url": j["url"] + "a" * 1110} for j in listings()]
    with pytest.raises(ValueError, match=r"Reduce reel.max_jobs"):
        script.write_script("Rajasthan", jobs, "hinglish", is_state=True)
