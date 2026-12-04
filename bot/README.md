# Бот записи в группы - студия пилатеса на Макаёнка

Python 3.11 + aiogram 3 + SQLite, без платных сервисов. Расписание, группы, лимиты мест, цены и правила - в `config.json` (помечено «демо»). Полное описание - в `../README.md`.

```bash
cp .env.example .env          # BOT_TOKEN, BOT_USERNAME, ADMIN_IDS, DEMO_MODE
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.main --check    # сухая проверка без токена и сети
pytest -q                     # правила + сквозной сценарий показа через фейковую сессию Telegram
python -m app.main
```

После правки `config.json`: `python -m app.sync_public` (сайт и веб-эмулятор читают `public/data/config.js`).

## Структура

```
app/config.py       config.json + .env, расписание -> занятия (Session)
app/db.py           SQLite: клиенты, записи, анкеты пробного, абонементы, лист ожидания
app/studio.py       правила без Telegram: места, отмена с дедлайном, лист ожидания с удержанием, списание
app/notify.py       доставка событий клиенту и тренерам
app/scheduler.py    напоминание за 3 ч, таймаут предложений из листа ожидания
app/seed.py         демо-клиентки (DEMO_MODE=1)
app/api.py          HTTP API :8825
app/sync_public.py  config.json -> public/data/config.js
app/handlers/       client, trial (анкета пробного), admin (тренер), demo
tests/              pytest: правила, сценарий бота, API, синхронизация конфига
```
