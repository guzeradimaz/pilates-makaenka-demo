"""Загрузка config.json (расписание, группы, цены, правила - одно место для бота, сайта и эмулятора) и .env."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = BASE_DIR / "config.json"
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _load_dotenv(path: Path) -> None:
    """Мини-загрузчик .env без зависимостей (не перезаписывает уже заданные переменные)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class Group:
    id: str
    name: str
    short: str
    duration: int
    seats: int
    trial: bool
    desc: str = ""


@dataclass(frozen=True)
class Session:
    """Одно занятие в календаре: дата-время + группа. sid - компактный id для callback_data."""
    start: datetime
    group_id: str

    @property
    def sid(self) -> str:
        return self.start.strftime("%Y%m%d%H%M") + self.group_id

    @property
    def key(self) -> str:
        return self.start.strftime("%Y-%m-%dT%H:%M")

    @staticmethod
    def parse(sid: str) -> "Session":
        return Session(datetime.strptime(sid[:12], "%Y%m%d%H%M"), sid[12:])


@dataclass
class Membership:
    classes: int
    price: float
    valid_days: int


@dataclass
class Config:
    raw: dict
    studio: dict
    tz: ZoneInfo
    currency: str
    groups: dict[str, Group]
    schedule: list[dict]
    prices: dict
    memberships: dict[int, Membership]
    rules: dict
    trial_form: dict
    api_port: int
    token: str = ""
    admin_ids: set[int] = field(default_factory=set)
    demo_mode: bool = False
    db_path: str = "data/pilates.db"
    bot_username: str = ""

    # правила одним свойством каждое, чтобы не таскать словарь по коду
    @property
    def booking_days(self) -> int:
        return int(self.rules.get("booking_days", 14))

    @property
    def reminder_hours(self) -> int:
        return int(self.rules.get("reminder_hours", 3))

    @property
    def cancel_hours(self) -> int:
        return int(self.rules.get("cancel_hours", 8))

    @property
    def hold_minutes(self) -> int:
        return int(self.rules.get("waitlist_hold_minutes", 30))

    @property
    def renew_warn_left(self) -> int:
        return int(self.rules.get("renew_warn_left", 1))

    def now(self) -> datetime:
        """Текущее время в Минске без tzinfo (в БД всё хранится в локальном времени студии)."""
        return datetime.now(self.tz).replace(tzinfo=None, second=0, microsecond=0)

    def sessions_on(self, day: date) -> list[Session]:
        wd = WEEKDAYS[day.weekday()]
        out = []
        for s in self.schedule:
            if s["day"] == wd:
                h, m = map(int, s["time"].split(":"))
                out.append(Session(datetime(day.year, day.month, day.day, h, m), s["group"]))
        return sorted(out, key=lambda x: x.start)

    def sessions_between(self, start: date, days: int) -> list[Session]:
        out: list[Session] = []
        for i in range(days):
            out += self.sessions_on(start + timedelta(days=i))
        return out

    def is_scheduled(self, s: Session) -> bool:
        return s.group_id in self.groups and s in self.sessions_on(s.start.date())


def load_config(path: str | Path | None = None, env_file: str | Path | None = None) -> Config:
    _load_dotenv(Path(env_file) if env_file else BASE_DIR / ".env")
    path = Path(path or os.getenv("CONFIG_PATH") or DEFAULT_CONFIG)
    data = json.loads(path.read_text(encoding="utf-8"))
    groups = {g["id"]: Group(g["id"], g["name"], g.get("short", g["name"]), int(g["duration"]), int(g["seats"]),
                             bool(g.get("trial", True)), g.get("desc", "")) for g in data["groups"]}
    for s in data["schedule"]:
        if s["group"] not in groups:
            raise ValueError(f"config.json: в расписании неизвестная группа {s['group']}")
        if s["day"] not in WEEKDAYS:
            raise ValueError(f"config.json: неизвестный день {s['day']} (нужно mon..sun)")
    memberships = {int(m["classes"]): Membership(int(m["classes"]), m["price"], int(m["valid_days"]))
                   for m in data["prices"]["memberships"]}
    admin_ids = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x}
    return Config(
        raw=data,
        studio=data["studio"],
        tz=ZoneInfo(data.get("timezone", "Europe/Minsk")),
        currency=data.get("currency", "BYN"),
        groups=groups,
        schedule=data["schedule"],
        prices=data["prices"],
        memberships=memberships,
        rules=data.get("rules", {}),
        trial_form=data.get("trial_form", {}),
        api_port=int(os.getenv("API_PORT") or data.get("api_port", 8825)),
        token=os.getenv("BOT_TOKEN", ""),
        admin_ids=admin_ids,
        demo_mode=os.getenv("DEMO_MODE", "0") == "1",
        db_path=os.getenv("DB_PATH", str(BASE_DIR / "data" / "pilates.db")),
        bot_username=os.getenv("BOT_USERNAME", ""),
    )
