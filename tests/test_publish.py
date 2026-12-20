import pytest

from jobradar import publish


class Resp:
    def __init__(self, data, status=200):
        self._data, self.status_code, self.content = data, status, b"x"

    def json(self):
        return self._data


def test_publish_flow(monkeypatch, tmp_path):
    monkeypatch.setenv("IG_USER_ID", "17841")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "tok")
    monkeypatch.setenv("IG_GRAPH_VERSION", "v24.0")
    video = tmp_path / "reel.mp4"
    video.write_bytes(b"0" * 1234)
    calls, statuses = [], iter(["IN_PROGRESS", "FINISHED"])

    def post(url, data=None, headers=None, timeout=None):
        calls.append(("POST", url, headers))
        if url.endswith("/17841/media"):
            assert data["media_type"] == "REELS" and data["upload_type"] == "resumable"
            return Resp({"id": "C1"})
        if "rupload.facebook.com" in url:
            assert headers["file_size"] == "1234" and headers["Authorization"] == "OAuth tok"
            return Resp({"success": True})
        if url.endswith("/media_publish"):
            assert data["creation_id"] == "C1"
            return Resp({"id": "M1"})
        raise AssertionError(url)

    monkeypatch.setattr(publish.requests, "post", post)
    monkeypatch.setattr(publish.requests, "get", lambda url, params=None, timeout=None: Resp({"status_code": next(statuses)}))
    monkeypatch.setattr(publish.time, "sleep", lambda s: None)

    assert publish.publish_reel(video, "caption") == "M1"
    assert [c[1].split("/")[-1] for c in calls] == ["media", "C1", "media_publish"]


def test_publish_reports_processing_error(monkeypatch, tmp_path):
    monkeypatch.setenv("IG_USER_ID", "1")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "t")
    video = tmp_path / "v.mp4"
    video.write_bytes(b"0")
    monkeypatch.setattr(publish.requests, "post", lambda *a, **k: Resp({"id": "C"}))
    monkeypatch.setattr(publish.requests, "get", lambda *a, **k: Resp({"status_code": "ERROR", "status": "bad codec"}))
    with pytest.raises(publish.InstagramError, match="bad codec"):
        publish.publish_reel(video, "c")


def test_publish_needs_credentials(monkeypatch, tmp_path):
    monkeypatch.delenv("IG_USER_ID", raising=False)
    with pytest.raises(publish.InstagramError, match="IG_USER_ID"):
        publish.publish_reel(tmp_path / "x.mp4", "c")
