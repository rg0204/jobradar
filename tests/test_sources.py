from datetime import date

import yaml

from jobradar import ROOT, collect, db, rank
from tests.test_pipeline import FIX

TODAY = date(2026, 12, 21)


def source(name):
    for s in yaml.safe_load((ROOT / "config" / "sources.yaml").read_text())["sources"]:
        if s["name"] == name:
            return s
    raise KeyError(name)


def test_rpsc_items_keep_new_advertisements_only():
    src = source("RPSC - Recruitment Advertisements")
    jobs = [j for j in collect.parse_html((FIX / "rpsc_ra.html").read_text(), src) if collect.keep(j, src, TODAY)]
    # corrigendum dropped, July ad too old (> 120 days), December ad kept
    assert [j["title"] for j in jobs] == ["Advt. No. 06/2026-27 for Junior Accountant - 2026"]
    assert jobs[0]["url"] == "https://rpsc.rajasthan.gov.in/Static/RecruitmentAdvertisements/C.pdf"
    assert jobs[0]["published"] == "2026-12-10"


def test_rssb_json_feed():
    src = source("RSSB - Advertisements")
    jobs = [j for j in collect.parse_json((FIX / "rssb_adv.json").read_text(), src) if collect.keep(j, src, TODAY)]
    # amended (current) and original detailed ads kept; Forester too old (> 120 days)
    assert [j["title"] for j in jobs] == ["Junior Engineer (JEN) 2026 - Amended Detailed Advertisement",
                                          "Junior Engineer (JEN) 2026 - Detailed Advertisement"]
    assert jobs[1]["url"] == "https://rssb.rajasthan.gov.in/storage/advertisement_item/2.pdf"
    assert jobs[0]["published"] == "2026-11-17"


def test_to_iso_date():
    assert collect.to_iso_date("18 Dec 2026") == "2026-12-18"
    assert collect.to_iso_date("2026-11-17T05:00:00.000000Z") == "2026-11-17"
    assert collect.to_iso_date("") is None


def test_jobs_without_last_date_never_reach_a_reel(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    for title, last in [("No date job", None), ("Dated job", "2027-01-10")]:
        db.insert_job(conn, {"source": "s", "title": title, "url": f"https://x/{title}"})
        db.update_job(conn, db.job_id(f"https://x/{title}"), qualifications=["12th"], states=["Rajasthan"],
                      last_date=last, job_type="govt", score=10)
    _, jobs = rank.pick_reel_jobs(db.all_jobs(conn), 5, state="Rajasthan", today=TODAY)
    assert [j["title"] for j in jobs] == ["Dated job"]


def test_kruti_dev_last_date_cue():
    from jobradar import tag
    # "आवेदन की अंतिम तिथि 17-12-2026" in Kruti Dev
    assert tag.find_last_date("vkosnu dh vafre frfFk 17-12-2026") == date(2026, 12, 17)
    # a generic mention without a date gives nothing
    assert tag.find_last_date("vkosnu djus dh vafre frfFk rd dk izLrqr djuk gksxkA") is None
