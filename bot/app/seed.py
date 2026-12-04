"""Демо-наполнение (только DEMO_MODE=1): демо-клиентки занимают места по config.json -> demo.fill,
у двоих абонемент на исходе - чтобы тренер сразу видел список «заканчиваются»."""
from __future__ import annotations

from datetime import timedelta

from .config import WEEKDAYS, Config, Session
from .db import Repo


def fill_for(cfg: Config, s: Session) -> int:
    demo = cfg.raw.get("demo", {})
    key = f"{WEEKDAYS[s.start.weekday()]} {s.start:%H:%M} {s.group_id}"
    n = demo.get("fill", {}).get(key, demo.get("default_fill", {}).get(s.group_id, 0))
    return min(int(n), cfg.groups[s.group_id].seats)


def fake_ids(repo: Repo) -> list[int]:
    return [r["id"] for r in repo.conn.execute("SELECT id FROM users WHERE id<0 ORDER BY id DESC")]


def seed_if_empty(repo: Repo) -> int:
    """Создаёт демо-клиенток (один раз) и заполняет занятия на booking_days вперёд, где демо-записей ещё нет.
    Можно вызывать при каждом старте и после /demo_reset: новые дни дозаполнятся, старые не трогаются."""
    cfg = repo.cfg
    now = cfg.now()
    ids = fake_ids(repo)
    if not ids:
        names = cfg.raw.get("demo", {}).get("clients") or [f"Клиентка {i} (демо)" for i in range(1, 9)]
        price = cfg.memberships.get(8, next(iter(cfg.memberships.values()))).price
        for i, name in enumerate(names, 1):
            repo.ensure_user(-i, None, name, "demo")
            left = 1 if i in (3, 6) else 3 + i % 5
            sub = repo.add_membership(-i, 8, price, now - timedelta(days=20), now + timedelta(days=10 + i * 3))
            repo.set_membership(sub.id, left=left)
        ids = fake_ids(repo)
    n = 0
    for k, s in enumerate(cfg.sessions_between(now.date(), cfg.booking_days)):
        if any(b.user_id < 0 for b in repo.session_bookings(s, ("active", "attended", "noshow", "cancelled", "late_cancel"))):
            continue
        for j in range(fill_for(cfg, s)):
            repo.add_booking(ids[(k + j) % len(ids)], s, "membership")
            n += 1
    return n
