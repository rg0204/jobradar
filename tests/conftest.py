import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def pytest_configure():
    import os
    os.environ.pop("ANTHROPIC_API_KEY", None)
    os.environ.pop("GOOGLE_TTS_API_KEY", None)
