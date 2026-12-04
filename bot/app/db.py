"""SQLite: клиенты, записи на занятия, анкеты пробного, абонементы, лист ожидания."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from .config import Config, Session

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY,            -- Telegram id; отрицательные - демо-клиенты из сида
  username TEXT, name TEXT, phone TEXT,
  demo_admin INTEGER NOT NULL DEFAULT 0,
  source TEXT, created TEXT
);
CREATE TABLE IF NOT EXISTS bookings(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  start TEXT NOT NULL,               -- 2026-12-08T19:00, локальное время студии
  group_id TEXT NOT NULL,
  kind TEXT NOT NULL,                -- membership | single | trial
  status TEXT NOT NULL DEFAULT 'active',  -- active | cancelled | late_cancel | attended | noshow
  reminded INTEGER NOT NULL DEFAULT 0,
  membership_id INTEGER,
  created TEXT
);
CREATE INDEX IF NOT EXISTS ix_b_sess ON bookings(start, group_id, status);
CREATE TABLE IF NOT EXISTS trials(
  user_id INTEGER PRIMARY KEY,
  experience TEXT, note TEXT, goal TEXT, created TEXT
);
CREATE TABLE IF NOT EXISTS memberships(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  total INTEGER NOT NULL, left INTEGER NOT NULL,
  price REAL, paid_at TEXT, expires TEXT,
  renew_asked INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS waitlist(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  start TEXT NOT NULL, group_id TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'waiting',  -- waiting | offered | booked | passed | cancelled
  created TEXT, offered_at TEXT
);
"""

FMT = "%Y-%m-%dT%H:%M"


def ts(dt: datetime) -> str:
    return dt.strftime(FMT)


def parse_ts(s: str) -> datetime:
    return datetime.strptime(s, FMT)


@dataclass
class Booking:
    id: int
    user_id: int
    start: datetime
    group_id: str
    kind: str
    status: str
    reminded: int
    membership_id: int | None

    @property
    def session(self) -> Session:
        return Session(self.start, self.group_id)


@dataclass
class Sub:
    id: int
    user_id: int
    total: int
    left: int
    price: float
    paid_at: datetime
    expires: datetime
    renew_asked: int
    active: int


@dataclass
class Wait:
    id: int
    user_id: int
    start: datetime
    group_id: str
    status: str
    offered_at: datetime | None

    @property
    def session(self) -> Session:
        return Session(self.start, self.group_id)


class Repo:
    def __init__(self, cfg: Config, path: str | None = None):
        self.cfg = cfg
        path = path or cfg.db_path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def _x(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        cur = self.conn.execute(sql, args)
        self.conn.commit()
        return cur

    # ---------- users ----------
    def ensure_user(self, uid: int, username: str | None = None, name: str | None = None, source: str | None = None) -> None:
        self._x("INSERT OR IGNORE INTO users(id, username, name, source, created) VALUES(?,?,?,?,?)",
                (uid, username, name, source, ts(self.cfg.now())))
        if name:
            self._x("UPDATE users SET name=COALESCE(name, ?) WHERE id=?", (name, uid))

    def get_user(self, uid: int) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()

    def update_user(self, uid: int, **kw) -> None:
        cols = ", ".join(f"{k}=?" for k in kw)
        self._x(f"UPDATE users SET {cols} WHERE id=?", (*kw.values(), uid))

    def user_name(self, uid: int) -> str:
        u = self.get_user(uid)
        if not u:
            return f"id{uid}"
        return u["name"] or (f"@{u['username']}" if u["username"] else f"id{uid}")

    def is_admin(self, uid: int) -> bool:
        if uid in self.cfg.admin_ids:
            return True
        u = self.get_user(uid)
        return bool(self.cfg.demo_mode and u and u["demo_admin"])

    def admins(self) -> list[int]:
        ids = set(self.cfg.admin_ids)
        if self.cfg.demo_mode:
            ids |= {r["id"] for r in self.conn.execute("SELECT id FROM users WHERE demo_admin=1")}
        return sorted(ids)

    def clients(self, limit: int = 20) -> list[sqlite3.Row]:
        """Клиенты для «отметить оплату»: сначала те, у кого есть записи, свежие сверху."""
        return self.conn.execute(
            "SELECT u.*, MAX(b.created) AS last FROM users u LEFT JOIN bookings b ON b.user_id=u.id "
            "GROUP BY u.id ORDER BY last IS NULL, last DESC, u.created DESC LIMIT ?", (limit,)).fetchall()

    # ---------- bookings ----------
    @staticmethod
    def _b(r: sqlite3.Row) -> Booking:
        return Booking(r["id"], r["user_id"], parse_ts(r["start"]), r["group_id"], r["kind"], r["status"],
                       r["reminded"], r["membership_id"])

    def add_booking(self, uid: int, s: Session, kind: str) -> Booking:
        cur = self._x("INSERT INTO bookings(user_id, start, group_id, kind, created) VALUES(?,?,?,?,?)",
                      (uid, s.key, s.group_id, kind, ts(self.cfg.now())))
        return self.get_booking(cur.lastrowid)

    def get_booking(self, bid: int) -> Booking | None:
        r = self.conn.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone()
        return self._b(r) if r else None

    def set_booking(self, bid: int, **kw) -> None:
        cols = ", ".join(f"{k}=?" for k in kw)
        self._x(f"UPDATE bookings SET {cols} WHERE id=?", (*kw.values(), bid))

    def session_bookings(self, s: Session, statuses: tuple[str, ...] = ("active", "attended", "noshow")) -> list[Booking]:
        q = ",".join("?" * len(statuses))
        rows = self.conn.execute(f"SELECT * FROM bookings WHERE start=? AND group_id=? AND status IN ({q}) ORDER BY id",
                                 (s.key, s.group_id, *statuses)).fetchall()
        return [self._b(r) for r in rows]

    def taken(self, s: Session) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM bookings WHERE start=? AND group_id=? AND status IN ('active','attended','noshow')",
                                 (s.key, s.group_id)).fetchone()[0]

    def seats_left(self, s: Session) -> int:
        return max(0, self.cfg.groups[s.group_id].seats - self.taken(s))

    def user_booking_for(self, uid: int, s: Session) -> Booking | None:
        r = self.conn.execute("SELECT * FROM bookings WHERE user_id=? AND start=? AND group_id=? AND status='active'",
                              (uid, s.key, s.group_id)).fetchone()
        return self._b(r) if r else None

    def upcoming(self, uid: int) -> list[Booking]:
        rows = self.conn.execute("SELECT * FROM bookings WHERE user_id=? AND status='active' AND start>=? ORDER BY start",
                                 (uid, ts(self.cfg.now()))).fetchall()
        return [self._b(r) for r in rows]

    def history(self, uid: int, limit: int = 5) -> list[Booking]:
        rows = self.conn.execute("SELECT * FROM bookings WHERE user_id=? AND status IN ('attended','late_cancel') "
                                 "ORDER BY start DESC LIMIT ?", (uid, limit)).fetchall()
        return [self._b(r) for r in rows]

    def due_reminders(self, now: datetime, hours: int) -> list[Booking]:
        rows = self.conn.execute(
            "SELECT * FROM bookings WHERE status='active' AND reminded=0 AND user_id>0 AND start>? AND start<=?",
            (ts(now), ts(now + timedelta(hours=hours)))).fetchall()
        return [self._b(r) for r in rows]

    # ---------- trials ----------
    def save_trial(self, uid: int, experience: str, note: str, goal: str) -> None:
        self._x("INSERT OR REPLACE INTO trials(user_id, experience, note, goal, created) VALUES(?,?,?,?,?)",
                (uid, experience, note, goal, ts(self.cfg.now())))

    def get_trial(self, uid: int) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM trials WHERE user_id=?", (uid,)).fetchone()

    def had_trial(self, uid: int) -> bool:
        return self.conn.execute("SELECT 1 FROM bookings WHERE user_id=? AND kind='trial' AND status IN ('active','attended')",
                                 (uid,)).fetchone() is not None

    # ---------- memberships ----------
    @staticmethod
    def _m(r: sqlite3.Row) -> Sub:
        return Sub(r["id"], r["user_id"], r["total"], r["left"], r["price"], parse_ts(r["paid_at"]), parse_ts(r["expires"]),
                   r["renew_asked"], r["active"])

    def add_membership(self, uid: int, total: int, price: float, paid_at: datetime, expires: datetime) -> Sub:
        self._x("UPDATE memberships SET active=0 WHERE user_id=? AND active=1 AND left<=0", (uid,))
        cur = self._x("INSERT INTO memberships(user_id, total, left, price, paid_at, expires) VALUES(?,?,?,?,?,?)",
                      (uid, total, total, price, ts(paid_at), ts(expires)))
        return self.get_membership(cur.lastrowid)

    def get_membership(self, mid: int) -> Sub | None:
        r = self.conn.execute("SELECT * FROM memberships WHERE id=?", (mid,)).fetchone()
        return self._m(r) if r else None

    def active_membership(self, uid: int) -> Sub | None:
        """Действующий абонемент: не просрочен и есть занятия; самый старый первым (сначала тратим его)."""
        r = self.conn.execute("SELECT * FROM memberships WHERE user_id=? AND active=1 AND left>0 AND expires>=? ORDER BY id LIMIT 1",
                              (uid, ts(self.cfg.now()))).fetchone()
        return self._m(r) if r else None

    def last_membership(self, uid: int) -> Sub | None:
        r = self.conn.execute("SELECT * FROM memberships WHERE user_id=? ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
        return self._m(r) if r else None

    def set_membership(self, mid: int, **kw) -> None:
        cols = ", ".join(f"{k}=?" for k in kw)
        self._x(f"UPDATE memberships SET {cols} WHERE id=?", (*kw.values(), mid))

    def ending_memberships(self, left_max: int, days: int = 5) -> list[Sub]:
        """Для тренера: у кого осталось <= left_max занятий или срок кончается в ближайшие days дней."""
        now = self.cfg.now()
        soon = ts(now + timedelta(days=days))
        rows = self.conn.execute("SELECT * FROM memberships WHERE active=1 AND (left<=? OR expires<=?) ORDER BY left, expires",
                                 (left_max, soon)).fetchall()
        return [self._m(r) for r in rows]

    # ---------- waitlist ----------
    @staticmethod
    def _w(r: sqlite3.Row) -> Wait:
        return Wait(r["id"], r["user_id"], parse_ts(r["start"]), r["group_id"], r["status"],
                    parse_ts(r["offered_at"]) if r["offered_at"] else None)

    def add_wait(self, uid: int, s: Session) -> Wait:
        r = self.conn.execute("SELECT * FROM waitlist WHERE user_id=? AND start=? AND group_id=? AND status IN ('waiting','offered')",
                              (uid, s.key, s.group_id)).fetchone()
        if r:
            return self._w(r)
        cur = self._x("INSERT INTO waitlist(user_id, start, group_id, created) VALUES(?,?,?,?)",
                      (uid, s.key, s.group_id, ts(self.cfg.now())))
        return self.get_wait(cur.lastrowid)

    def get_wait(self, wid: int) -> Wait | None:
        r = self.conn.execute("SELECT * FROM waitlist WHERE id=?", (wid,)).fetchone()
        return self._w(r) if r else None

    def set_wait(self, wid: int, **kw) -> None:
        cols = ", ".join(f"{k}=?" for k in kw)
        self._x(f"UPDATE waitlist SET {cols} WHERE id=?", (*kw.values(), wid))

    def queue(self, s: Session) -> list[Wait]:
        rows = self.conn.execute("SELECT * FROM waitlist WHERE start=? AND group_id=? AND status IN ('waiting','offered') ORDER BY id",
                                 (s.key, s.group_id)).fetchall()
        return [self._w(r) for r in rows]

    def user_waits(self, uid: int) -> list[Wait]:
        rows = self.conn.execute("SELECT * FROM waitlist WHERE user_id=? AND status IN ('waiting','offered') AND start>=? ORDER BY start",
                                 (uid, ts(self.cfg.now()))).fetchall()
        return [self._w(r) for r in rows]

    def expired_offers(self, now: datetime, minutes: int) -> list[Wait]:
        edge = ts(now - timedelta(minutes=minutes))
        rows = self.conn.execute("SELECT * FROM waitlist WHERE status='offered' AND offered_at<=?", (edge,)).fetchall()
        return [self._w(r) for r in rows]

    # ---------- demo ----------
    def reset_user(self, uid: int) -> None:
        for t in ("bookings", "waitlist", "memberships", "trials"):
            self._x(f"DELETE FROM {t} WHERE user_id=?", (uid,))
