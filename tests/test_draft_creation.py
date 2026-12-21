from pathlib import Path

import pytest

from jobradar import __main__ as cli, db, updates


def test_render_failure_leaves_job_available(tmp_path, monkeypatch):
    conn = db.connect(tmp_path / "jobs.db")
    job = {"source": "test", "title": "Clerk", "url": "https://example.org/clerk"}
    db.insert_job(conn, job)
    items = db.all_jobs(conn)
    monkeypatch.setattr(cli, "OUT", tmp_path / "out")

    def broken_render(*args, **kwargs):
        raise RuntimeError("encoder failed")

    monkeypatch.setattr(cli.produce, "render_reel", broken_render)
    with pytest.raises(RuntimeError, match="encoder failed"):
        cli.save_draft(conn, "Graduate", items, {}, {}, None)
    assert db.all_jobs(conn)[0]["used_in_reel"] == 0
    assert not db.reels(conn)
    assert not list(cli.OUT.iterdir())


def test_exam_draft_claims_only_its_own_table(tmp_path, monkeypatch):
    conn = updates.connect(tmp_path / "jobs.db")
    url = "https://example.org/revised"
    db.insert_job(conn, {"title": "Notice", "source": "test", "url": url})
    item_id = db.job_id(url)
    conn.execute("INSERT INTO updates (id, source, title, url, fetched_at) VALUES (?, 'test', 'Notice', ?, CURRENT_TIMESTAMP)", (item_id, url))
    conn.commit()
    monkeypatch.setattr(cli, "OUT", tmp_path / "out")

    def render(data, directory, *args, **kwargs):
        directory.mkdir()
        path = directory / "reel.mp4"
        path.write_bytes(b"video")
        return path

    monkeypatch.setattr(cli.produce, "render_reel", render)
    args = (conn, "updates", [{"id": item_id}], {"caption": "Official news"}, {}, "rajasthan")
    rid, video = cli.save_draft(*args, exam_updates=True)
    assert Path(db.get_reel(conn, rid)["video_path"]).read_bytes() == video.read_bytes()
    assert (video.parent / "caption.txt").read_text() == "Official news"
    assert db.all_jobs(conn)[0]["used_in_reel"] == 0
    with pytest.raises(ValueError, match="already used"):
        cli.save_draft(*args, exam_updates=True)
    assert len(db.reels(conn)) == len(list(cli.OUT.iterdir())) == 1
