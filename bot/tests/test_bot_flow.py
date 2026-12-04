"""Сквозной сценарий показа через настоящий Dispatcher aiogram с подменённой сессией (без сети и токена):
новый клиент -> «Пробное занятие» -> анкета -> запись -> «как нас найти: каб. 310» -> тренер видит анкету ->
тренер отмечает абонемент на 8 -> запись -> «пришла» -> «осталось 7» -> группа заполнена -> лист ожидания ->
демо-клиентка отменила -> место предложено -> «Беру» -> тренер: /today."""
import asyncio
import itertools
from datetime import datetime

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import AnswerCallbackQuery, GetMe, SendLocation, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from app.main import build_dispatcher
from tests.conftest import ADMIN

CLIENT = 555
_ids = itertools.count(1)


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, GetMe):
            return User(id=1, is_bot=True, first_name="Bot", username="pilates_demo_bot")
        if isinstance(method, (SendMessage, SendLocation)):
            return Message(message_id=next(_ids), date=datetime.now(),
                           chat=Chat(id=getattr(method, "chat_id", 0) or 0, type="private"), text=getattr(method, "text", None))
        return True

    async def stream_content(self, *a, **kw):  # pragma: no cover
        yield b""

    async def close(self):
        pass


def user(uid, name="Катя"):
    return User(id=uid, is_bot=False, first_name=name, username=f"u{uid}")


def msg(uid, text=None, name="Катя"):
    return Message(message_id=next(_ids), date=datetime.now(), chat=Chat(id=uid, type="private"), from_user=user(uid, name), text=text)


def cb(uid, data, name="Катя"):
    return CallbackQuery(id=str(next(_ids)), from_user=user(uid, name), chat_instance="x", data=data, message=msg(uid, "кнопки"))


@pytest.fixture
def env(cfg, repo):
    session = FakeSession()
    bot = Bot("42:TEST", session=session)
    dp = build_dispatcher(cfg, repo)

    async def feed(ev):
        upd = Update(update_id=next(_ids), **({"message": ev} if isinstance(ev, Message) else {"callback_query": ev}))
        await dp.feed_update(bot, upd)

    return session, feed


def texts_to(session, chat_id):
    return [c.text for c in session.calls if isinstance(c, SendMessage) and c.chat_id == chat_id]


def last(session, chat_id):
    return [c for c in session.calls if isinstance(c, SendMessage) and c.chat_id == chat_id][-1]


def buttons(call):
    return [(b.text, b.callback_data) for row in call.reply_markup.inline_keyboard for b in row if b.callback_data]


def btn(call, startswith):
    return next(d for t, d in buttons(call) if t.startswith(startswith))


def test_show_scenario(env, repo, cfg):
    session, feed = env

    async def scenario():
        # тренер включён заранее (ADMIN_IDS), он тоже пользователь бота
        await feed(msg(ADMIN, "/start", name="Татьяна"))

        # 1. новый клиент пришёл из Instagram
        await feed(msg(CLIENT, "/start insta"))
        assert "Студия пилатеса на Макаёнка" in last(session, CLIENT).text
        assert repo.get_user(CLIENT)["source"] == "insta"

        # 2. пробное: анкета из 3 вопросов
        await feed(cb(CLIENT, "m:trial"))
        assert "1/3" in last(session, CLIENT).text
        await feed(cb(CLIENT, "tr:e:0"))
        assert "важно знать" in last(session, CLIENT).text
        await feed(msg(CLIENT, "Сидячая работа, хочу мягко начать"))
        assert "3/3" in last(session, CLIENT).text
        await feed(cb(CLIENT, "tr:g:0"))
        pick = last(session, CLIENT)
        # в выборе пробного - только группы с trial=true, у Вт 19:00 видно «2 места»
        labels = [t for t, _ in buttons(pick)]
        assert any(t.startswith("Вт 08.12 19:00 Мат · 2 места") for t in labels)
        assert not any("Индивидуально" in t for t in labels)
        await feed(cb(CLIENT, "tr:s:202612081900mat"))
        out = texts_to(session, CLIENT)
        assert any("Вы записаны на пробное" in t for t in out[-3:])
        assert any("каб. 310" in t and "3 этаж" in t for t in out[-3:])
        assert repo.seats_left(repo.upcoming(CLIENT)[0].session) == 1
        # тренер получил анкету
        assert any("Пробное" in t and "Сидячая работа" in t for t in texts_to(session, ADMIN))

        # 3. тренер отмечает оплату абонемента на 8
        await feed(cb(ADMIN, "a:pay", name="Татьяна"))
        assert ("Катя", f"a:pu:{CLIENT}") in buttons(last(session, ADMIN))
        await feed(cb(ADMIN, f"a:pu:{CLIENT}", name="Татьяна"))
        await feed(cb(ADMIN, f"a:pn:{CLIENT}:8", name="Татьяна"))
        assert "Абонемент на 8 занятий активен" in last(session, CLIENT).text

        # 4. обычная запись по абонементу, после занятия «осталось 7»
        await feed(cb(CLIENT, "m:sched:0"))
        await feed(cb(CLIENT, "s:202612091900mat"))
        assert "осталось 8 занятий" in last(session, CLIENT).text
        await feed(cb(CLIENT, "b:202612091900mat"))
        assert "Вы записаны" in last(session, CLIENT).text
        bid = next(b.id for b in repo.upcoming(CLIENT) if b.start.day == 9)
        await feed(cb(ADMIN, f"a:at:{bid}", name="Татьяна"))
        assert "Осталось 7 занятий" in last(session, CLIENT).text

        # 5. группа в чт 19:00 заполнена -> лист ожидания
        await feed(cb(CLIENT, "s:202612101900mat"))
        card = last(session, CLIENT)
        assert "мест нет" in card.text
        await feed(cb(CLIENT, btn(card, "🕊")))
        assert "1-я в очереди" in last(session, CLIENT).text

        # 6. демо-клиентка отменила -> место предложено первой в очереди
        await feed(msg(CLIENT, "/demo_cancel_other"))
        offer = last(session, CLIENT)
        assert "Освободилось место" in offer.text
        await feed(cb(CLIENT, btn(offer, "✅ Беру")))
        assert "Вы записаны" in last(session, CLIENT).text
        assert repo.user_booking_for(CLIENT, repo.upcoming(CLIENT)[-1].session)

        # 7. тренер: /today - группы, имена, абонементы на исходе
        await feed(msg(ADMIN, "/today", name="Татьяна"))
        today = last(session, ADMIN).text
        assert "09:00 Мат" in today and "Заканчиваются абонементы" in today

        # 8. отмена: в чт меньше 8 ч - предупреждение о списании (переводим часы)
        await feed(cb(CLIENT, "m:my"))
        assert "Отмена без списания" in last(session, CLIENT).text

    asyncio.run(scenario())
    assert not [c for c in session.calls if isinstance(c, AnswerCallbackQuery) and c.show_alert]


def test_non_admin_blocked(env):
    session, feed = env

    async def go():
        await feed(msg(CLIENT, "/today"))
        assert "для тренера" in last(session, CLIENT).text
        await feed(cb(CLIENT, "a:pay"))

    asyncio.run(go())
    assert any(isinstance(c, AnswerCallbackQuery) and c.show_alert for c in session.calls)


def test_demo_admin_and_reset(env, repo):
    session, feed = env

    async def go():
        await feed(msg(CLIENT, "/demo_admin"))
        assert repo.is_admin(CLIENT)
        await feed(msg(CLIENT, "/demo_pay8"))
        assert "активен" in last(session, CLIENT).text
        await feed(cb(CLIENT, "b:202612081900mat"))
        await feed(msg(CLIENT, "/demo_visit"))
        assert "Осталось 7" in last(session, CLIENT).text
        await feed(msg(CLIENT, "/demo_reset"))
        assert repo.last_membership(CLIENT) is None and not repo.upcoming(CLIENT)

    asyncio.run(go())
