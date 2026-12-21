import pytest

from jobradar import db, tag
from jobradar.__main__ import cmd_tag


@pytest.mark.parametrize(("notice", "expected"), [
    ("Application fee: Rs. 2,500. Security deposit ₹5,000.", None),
    ("Salary as per rules. Registration charge: INR 1,200.", None),
    ("Rs. 12,000. Read the notice.", None),
    ("Security deposit Rs 3,000. Salary: ₹25,000 - ₹30,000 per month.", "₹25,000 - ₹30,000 per month"),
    ("Fee ₹1,200. Stipend of Rs 8,000.", "₹8,000"),
    ("वेतन ₹18,000", "₹18,000"),
    ("Application fee Rs. 4,000. Pay Level-5.", "Pay Level 5"),
])
def test_only_attributed_pay_reaches_the_reel(notice, expected):
    assert tag.find_salary(notice) == expected


@pytest.mark.parametrize("board", ["RSSB - Advertisements", "RPSC - Recruitment Advertisements"])
def test_retag_existing_unused_notices(board):
    conn = db.connect(":memory:")
    for url, used in [("https://example.org/a", 0), ("https://example.org/b", 1)]:
        db.insert_job(conn, {"url": url, "title": "Recruitment", "source": board, "source_kind": "govt",
                             "summary": "Application fee Rs. 1,500"})
        db.update_job(conn, db.job_id(url), job_type="govt", salary="₹1,500", score=9, used_in_reel=used)
    cmd_tag(conn, {})
    unused, = db.all_jobs(conn, "used_in_reel = 0")
    assert unused["salary"] is None and unused["states"] == ["Rajasthan"] and unused["score"] == 0
    used, = db.all_jobs(conn, "used_in_reel = 1")
    assert used["salary"] == "₹1,500" and used["states"] == [] and used["score"] == 9
    db.update_job(conn, unused["id"], score=6)
    cmd_tag(conn, {})
    assert db.all_jobs(conn, "used_in_reel = 0")[0]["score"] == 6
