import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import load_config  # noqa: E402
from app.db import Repo  # noqa: E402
from app.seed import seed_if_empty  # noqa: E402

# фиксированное «сейчас»: понедельник 7 декабря 2026, 08:00 по Минску
NOW = datetime(2026, 12, 7, 8, 0)
ADMIN = 900


class Clock:
    def __init__(self):
        self.now = NOW


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def cfg(monkeypatch, tmp_path, clock):
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.setenv("ADMIN_IDS", str(ADMIN))
    monkeypatch.setenv("DEMO_MODE", "1")
    monkeypatch.delenv("CONFIG_PATH", raising=False)
    c = load_config(env_file=tmp_path / "none.env")
    monkeypatch.setattr(type(c), "now", lambda self: clock.now)
    return c


@pytest.fixture
def repo(cfg, tmp_path):
    r = Repo(cfg, str(tmp_path / "t.db"))
    seed_if_empty(r)
    return r
