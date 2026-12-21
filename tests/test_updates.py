from datetime import date

import yaml

from jobradar import ROOT, produce, updates
from tests.test_pipeline import FIX

TODAY = date(2026, 12, 21)


def sources():
    return {s["name"]: s for s in yaml.safe_load((ROOT / "config" / "sources.yaml").read_text())["update_sources"]}


def load(conn, monkeypatch):
    pages = {"https://rssb.rajasthan.gov.in/news": (FIX / "rssb_news.html").read_text(),
             "https://rpsc.rajasthan.gov.in/": (FIX / "rpsc_home.html").read_text()}
    monkeypatch.setattr(updates.collect, "fetch", lambda url: pages[url])
    return updates.collect_updates(conn, list(sources().values()), today=TODAY)


def test_collect_reads_dates_and_skips_old_and_private(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    assert load(conn, monkeypatch) == {"RSSB - News": 5, "RPSC - Home": 3}  # old Forester + disqualified list dropped
    rows = {r["title"]: dict(r) for r in conn.execute("SELECT * FROM updates")}
    ras = rows["Result Preamble and Cutoff Marks (Qualified for Mains) for Raj. State And Sub. Services Comb. Comp  Exam - 2026"]
    assert ras["published"] == "2026-12-21" and ras["exam"] == "RAS Exam - 2026" and ras["category"] == "result"
    assert ras["url"] == "https://rpsc.rajasthan.gov.in/Static/Result/A.pdf"
    assert not any("Disqualified" in t for t in rows)


def test_categories_and_names():
    assert updates.categorize("Lab Attendant 2025 : District List for Exam")[0] == "exam_date"
    assert updates.categorize("Press Note For Question Objection")[0] == "answer_key"
    assert updates.categorize("Cut-off Marks for Additional Candidates Considered for Document Verification")[0] == "result"
    assert updates.split_title("Common Eligibility Test(Graduation Level) 2026 : Advertisement regarding Exam Schedule") \
        == ("CET (Graduation level) 2026", "Advertisement regarding Exam Schedule")
    assert updates.split_title("Press Note Regarding Interview Dates for Junior Chemist - 2025") \
        == ("Junior Chemist - 2025", "Press Note Regarding Interview Dates")
    assert updates.split_title("Model Answer Key for LECTURER - SPECIAL EDUCATION Comp. Exam - 2026 (Sec. Edu. Deptt.) "
                               "General Studies (Paper-I)")[0] == "Lecturer - Special Education Exam - 2026"
    assert updates.split_title("Result for Asst. Prof. (Sanskrit College Edu.) - 2024 (Vyakaran)")[0] \
        == "Asst. Prof. (Sanskrit College Edu.) - 2024"
    assert updates.split_title("UPPER PRIMARY SCHOOL TEACHER 2025 : Final Recommendation")[0] == "Upper Primary School Teacher 2025"


def test_pick_prefers_boosted_exams_and_one_per_exam_type(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    picked = updates.pick(conn, 4, 7, boost=["cet", "ras", "lab attendant"], today=TODAY)
    exams = [u["exam"] for u in picked]
    assert len(picked) == 4 and "RAS Exam - 2026" in exams
    assert all(u["published"] >= "2026-12-14" for u in picked)  # last 7 days only
    assert "Upper Primary School Teacher 2025" not in exams      # 11 days old


def test_updates_reel_script_and_slides(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    items = updates.pick(conn, 4, 7, today=TODAY)
    data = updates.write_script("Rajasthan", items, "hinglish")
    assert data["hook"] == "Rajasthan ke 4 bade exam updates!"
    assert data["hook_sub"] == "Wait for #1: Cut-off jaari!"  # the top update, in exact words
    top = data["slides"][-1]  # countdown: #1 comes last
    assert top["rank"] == 1 and top["pill"] == "Cut-off jaari" and top["source_url"].endswith(".pdf")
    assert [s["rank"] for s in data["slides"]] == [4, 3, 2, 1]
    for u in items:
        assert u["url"] in data["caption"]
    imgs = produce.render_slides(data, {"arch": True, "badge": "RAJASTHAN EXAM UPDATE"})
    assert len(imgs) == 6
    updates.mark_used(conn, items)
    assert updates.pick(conn, 4, 7, today=TODAY) == [] or all(u["id"] not in {i["id"] for i in items}
                                                               for u in updates.pick(conn, 4, 7, today=TODAY))


def test_updates_keep_publication_window_and_notice_meaning(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    item = updates.pick(conn, 1, 1, today=TODAY)[0]
    assert item["published"] == TODAY.isoformat()
    conn.execute("UPDATE updates SET published = '2026-12-22'")
    assert updates.pick(conn, 4, 7, today=TODAY) == []
    item.update(category="admit", exam="Driver 2024", what="Revised admit card instructions", board="RSSB")
    data = updates.write_script("Rajasthan", [item])
    assert "Revised admit card instructions" in data["caption"]
    assert "admit card jaari hua" not in data["voiceover"]
    assert "rpsc" not in data["hashtags"]


def test_exact_wording_for_each_notice():
    d = updates.detail
    assert d("Cut-off Marks for Additional Candidates Considered for Document Verification", "result", "hinglish") \
        == ("Cut-off jaari", "cut-off jaari hua")
    assert d("Last chance of Document Verification for Absent Candidates", "dv", "hindi")[1] \
        == "डॉक्यूमेंट वेरिफिकेशन का आखिरी मौका"
    assert d("Office Order Regarding the Schedule for Document Verification", "dv", "hinglish")[0] == "DV schedule"
    assert d("District List for Exam", "exam_date", "hinglish")[0] == "Exam district list"
    assert d("Something new", "other", "hinglish") == ("Notice", "nayi soochna aayi hai")


def test_pick_prefers_variety_of_types(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    picked = updates.pick(conn, 3, 7, today=TODAY)
    assert len({u["category"] for u in picked}) == 3  # no repeated type while others are available


def test_countdown_voice_and_call_to_action(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "t.db")
    load(conn, monkeypatch)
    items = updates.pick(conn, 3, 7, today=TODAY)
    data = updates.write_script("Rajasthan", items, "hinglish", voice_style="hindi", today=TODAY)
    v = data["voiceover"]
    assert v.index("नंबर 3") < v.index("नंबर 2") < v.index("नंबर 1")
    assert items[0]["exam"] in v[v.index("नंबर 1"):]  # the best is read last
    assert "सेव करो" in v and "शेयर करो" in v and "कमेंट" in v
    # notices from today or yesterday get a NEW sticker
    fresh = [s for s in data["slides"] if s["sticker"]]
    assert fresh and all(s["sticker"] == "NEW!" for s in fresh)
    plain = updates.write_script("Rajasthan", items, "hinglish", countdown=False, today=TODAY)
    assert plain["slides"][0]["rank"] == 1 and "Number" not in plain["voiceover"]
