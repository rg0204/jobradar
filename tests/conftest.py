import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def pytest_configure():
    import os
    os.environ.pop("ANTHROPIC_API_KEY", None)
    os.environ.pop("GOOGLE_TTS_API_KEY", None)


import pytest


@pytest.fixture(autouse=True)
def no_notice_downloads(monkeypatch):
    """Tests never download official notices; test_snapshot.py covers the picture offline."""
    from jobradar import snapshot
    monkeypatch.setattr(snapshot, "notice_snapshot", lambda *a, **k: None)
