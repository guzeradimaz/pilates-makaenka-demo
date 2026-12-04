"""Публикует bot/config.json для сайта и веб-эмулятора: public/data/config.js (window.STUDIO = {...}).

  python -m app.sync_public

Расписание, цены, лимиты мест и правила отмены живут в одном файле; сайт и эмулятор читают эту копию.
"""
from __future__ import annotations

import json

from .config import BASE_DIR, DEFAULT_CONFIG

TARGET = BASE_DIR.parent / "public" / "data" / "config.js"


def render() -> str:
    data = json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    body = json.dumps(data, ensure_ascii=False, indent=1)
    return ("/* Сгенерировано из bot/config.json: cd bot && python -m app.sync_public. Не править руками. */\n"
            f"window.STUDIO = {body};\n")


def main() -> None:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(render(), encoding="utf-8")
    print(f"written -> {TARGET}")


if __name__ == "__main__":
    main()
