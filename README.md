# Pilates on Makayonka: proposal, demos and a working group-booking bot

A commercial proposal with live demos, made for a small pilates studio in Minsk (12/1 Makayonka St, room 310, 3rd floor of a business centre; trainer Tatiana). The studio has no brand name on maps, so everything says «Студия пилатеса на Макаёнка». The demos are concepts made without the business's involvement. Groups, schedule, seat limits, prices and cancellation rules are placeholders marked «демо».

Unlike other demos, there is no external booking system here: **the bot is the booking system for groups**.

Live: https://guzerchuk.site/demo/pilates-makaenka/

| Path | What it is |
| --- | --- |
| `public/index.html` | Commercial proposal (КП): pains, offer, embedded demos, price, timeline |
| `public/bot/` | Web emulator of the Telegram bot (no token needed): schedule with seats left, trial with a 3-question form, route to room 310, membership «осталось 7», waitlist with a second demo client cancelling, trainer view, «Сценарий» autoplay |
| `public/site/` | One-page site: hero, schedule with seats, formats, prices and rules, trainer placeholder, «Как нас найти» with Yandex map, «Демо-версия» bar |
| `public/insta/` | Instagram Direct automation emulator (generic `index.html`, studio data in `brand.js`): answers «Есть место во вторник?» with a bot link |
| `public/data/config.js` | Generated from `bot/config.json`; the site and the emulator read it |
| `public/tokens.css` | Shared design tokens (warm oat, lavender-slate accent, Lora + Inter Tight) |
| `public/img/` | Stock photos from Wikimedia Commons; see `img/CREDITS.txt` |
| `bot/` | The real Telegram bot: Python 3.11 + aiogram 3 + SQLite, HTTP API on :8825, pytest suite, Docker |
| `DEMO_SCRIPT.md` | 2-minute phone demo script and questions for the trainer (Russian) |

## One config for everything

`bot/config.json` holds the studio address and route, groups (`seats`, `duration`, `trial`), the weekly `schedule`, `prices` (trial, single, personal, memberships 4/8/12 with validity), `rules` (`reminder_hours`, `cancel_hours`, `waitlist_hold_minutes`, `renew_warn_left`, `booking_days`) and the demo occupancy. After editing:

```bash
cd bot && python -m app.sync_public   # rewrites public/data/config.js for the site and emulator
pytest -q                              # test_sync fails if you forgot
```

## Run

Pages are static, no build step:

```bash
cd public && python3 -m http.server 8080
```

The bot:

```bash
cd bot
cp .env.example .env              # BOT_TOKEN, BOT_USERNAME, ADMIN_IDS (trainer's Telegram id), DEMO_MODE
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.main --check        # dry start, no token or network needed
pytest -q                         # rules + full show scenario through a fake Telegram session
python -m app.main                # long polling
```

What the bot does:

- **Client:** schedule for the week as buttons («Вт 08.12 19:00 Мат · 2 места») → session card → «Записаться». Bookings without a membership are «разовое, оплата на месте».
- **Trial:** experience → «есть ли что-то, о чём тренеру важно знать» (free text, seen only by the trainer) → goal → pick a class → booking → route «БЦ → 3 этаж → каб. 310» with photo placeholders and a map link. The trainer gets the form.
- **Memberships:** the trainer marks a payment (4/8/12), every attended class is deducted, the client sees «осталось 3 занятия»; at `renew_warn_left` left the client gets «продлить абонемент», the trainer gets the renew request.
- **Waitlist:** full group → «Сообщить, если освободится» → on any cancellation the seat is held for the first in queue for `waitlist_hold_minutes`, then offered to the next one. Nobody else can take a held seat.
- **Reminders and cancellations:** reminder `reminder_hours` before; cancelling later than `cancel_hours` before (or a no-show) deducts the class.
- **Trainer** (`ADMIN_IDS`): `/today` with ◀ ▶ days - who comes to each group with membership balance, «✅ пришла / ❌» buttons, list of ending memberships; «💳 Отметить оплату».
- **Demo mode** (`DEMO_MODE=1`): demo clients fill the groups from `config.json → demo`; `/demo` lists `/demo_admin` (trainer mode on your own account), `/demo_pay8`, `/demo_visit`, `/demo_remind`, `/demo_cancel_other` (a demo client cancels where you wait), `/demo_timeout`, `/demo_reset`.
- **HTTP API** on `8825`: `GET /health`, `GET /api/schedule?days=7` (seats left, queue length), `GET /api/config`.

## Docker

```bash
cd bot
cp .env.example .env   # fill in
docker compose up -d --build
```

SQLite lives in the `bot-data` volume (`/data/pilates.db`), `config.json` is mounted read-only (edit on the server → `docker compose restart`), API on `127.0.0.1:8825`.

## Deploy the pages

```bash
cd .. && ./deploy.sh pilates-makaenka
```

To point the site's buttons at the real bot, set `BOT_USERNAME` at the top of the script in `public/site/index.html` (links become `t.me/<bot>?start=trial` / `?start=book`) and redeploy.

## Viber option

Many clients in Minsk use Viber, and the studio phone is on Viber. The booking logic (`app/studio.py`, `app/db.py`) has no Telegram imports, so a Viber channel is a second front end over the same rules and database: a Viber Public Account bot (Viber REST API, webhook over HTTPS, rich-media keyboards instead of inline buttons) calling the same `studio.book / cancel / join_wait / accept_offer / attend / pay`. Estimate: +2-3 days, one database, the trainer keeps using Telegram.

## Для владелицы: карточки на картах (бесплатный бонус)

Сейчас в отзыве пишут, что «метка на карте стоит неверно», а в карточке нет названия студии. Это правится бесплатно, за 20-30 минут.

### Google Business Profile (Google Карты)

1. Откройте https://business.google.com и войдите тем Google-аккаунтом, который управляет карточкой. Если карточка не ваша - найдите её на Google Картах → «Это ваша компания?» → подтвердите владение (звонок, SMS или видео).
2. **Название:** «Изменить профиль» → «Название компании» → название студии (только реальное название, без слов вроде «лучший» - иначе карточку могут заблокировать).
3. **Метка:** «Изменить профиль» → «Местоположение» → «Адрес» → проверьте «ул. Макаёнка 12/1» и в поле дополнительного адреса укажите «каб. 310, 3 этаж» → «Изменить положение маркера» → перетащите булавку точно ко входу в нужный корпус БЦ → «Сохранить».
4. **Сайт и запись:** «Изменить профиль» → «Контакты» → сайт; «Ссылки для записи» → ссылка на бота.
5. **Фото:** «Добавить фото» → фото входа в БЦ, холла 3 этажа, двери каб. 310, зала. Подпишите первое фото «Вход».
6. Изменения проходят модерацию от нескольких часов до 3 дней.

### Яндекс Бизнес (Яндекс Карты)

1. Откройте https://yandex.ru/sprav (Яндекс Бизнес) и войдите. Если карточки нет в списке - найдите её на Яндекс Картах → «Исправить информацию» / «Я владелец» и подтвердите права.
2. **Название:** «Основная информация» → «Название» → название студии.
3. **Метка и вход:** «Адрес» → проверьте адрес, в «Уточнении» напишите «3 этаж, каб. 310» → «Изменить точку на карте» → поставьте точку у нужного входа. Если есть отдельный вход - добавьте «Вход» (точка входа).
4. **Сайт:** «Контакты» → «Сайт» и ссылка на Telegram-бота / Viber.
5. **Фото:** «Фото» → обложка и фото маршрута: вход в БЦ, лестница или лифт, дверь 310.
6. На свежие отзывы можно и дальше отвечать прямо в Яндекс Бизнесе, как вы уже делаете.

Если удобнее, сделаю это сам на созвоне - нужен только доступ к аккаунтам.

Author: Dmitry Guzerchuk, [guzerchuk.site](https://guzerchuk.site), [@guzerchuk](https://t.me/guzerchuk)
