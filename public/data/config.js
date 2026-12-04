/* Сгенерировано из bot/config.json: cd bot && python -m app.sync_public. Не править руками. */
window.STUDIO = {
 "_demo": "ДЕМО. Расписание, группы, лимиты мест, цены и правила отмены - примерные, заполнены для показа. Уточнить у Татьяны и поправить здесь: бот, сайт и веб-эмулятор читают этот файл.",
 "studio": {
  "name": "Студия пилатеса на Макаёнка",
  "short": "Пилатес на Макаёнка",
  "trainer": "Татьяна",
  "city": "Минск",
  "address": "ул. Макаёнка 12/1, каб. 310",
  "floor_hint": "3 этаж бизнес-центра, кабинет 310",
  "phone": "+375 44 729-67-10",
  "phone_tel": "+375447296710",
  "viber": "viber://chat?number=%2B375447296710",
  "instagram": "pilates_rajskaya_minsk",
  "map": {
   "lat": 53.9226,
   "lon": 27.6266,
   "verified": false,
   "note": "уточнить: точку ставим у нужного входа в БЦ после звонка Татьяне"
  },
  "how_to_find": [
   {
    "title": "Бизнес-центр на Макаёнка 12/1",
    "text": "Вход в здание - уточнить, с какой стороны",
    "photo": "Фото: вход в БЦ"
   },
   {
    "title": "Поднимитесь на 3 этаж",
    "text": "Лифт или лестница",
    "photo": "Фото: холл 3 этажа"
   },
   {
    "title": "Кабинет 310",
    "text": "По коридору, табличка на двери",
    "photo": "Фото: дверь каб. 310"
   }
  ],
  "map_warning": "Метка на картах может стоять неточно - ориентируйтесь по этим шагам."
 },
 "timezone": "Europe/Minsk",
 "currency": "BYN",
 "groups": [
  {
   "id": "mat",
   "name": "Мат-пилатес",
   "short": "Мат",
   "duration": 55,
   "seats": 6,
   "trial": true,
   "desc": "Группа на ковриках, до 6 человек"
  },
  {
   "id": "reformer",
   "name": "Пилатес на реформере",
   "short": "Реформер",
   "duration": 55,
   "seats": 3,
   "trial": true,
   "desc": "Мини-группа, до 3 человек",
   "_demo": "оставить, только если в студии есть реформеры"
  },
  {
   "id": "personal",
   "name": "Индивидуальное занятие",
   "short": "Индивидуально",
   "duration": 55,
   "seats": 1,
   "trial": false,
   "desc": "Один на один с тренером"
  }
 ],
 "schedule": [
  {
   "day": "mon",
   "time": "09:00",
   "group": "mat"
  },
  {
   "day": "mon",
   "time": "19:00",
   "group": "mat"
  },
  {
   "day": "tue",
   "time": "19:00",
   "group": "mat"
  },
  {
   "day": "tue",
   "time": "20:15",
   "group": "reformer"
  },
  {
   "day": "wed",
   "time": "10:00",
   "group": "mat"
  },
  {
   "day": "wed",
   "time": "19:00",
   "group": "mat"
  },
  {
   "day": "thu",
   "time": "19:00",
   "group": "mat"
  },
  {
   "day": "thu",
   "time": "20:15",
   "group": "reformer"
  },
  {
   "day": "fri",
   "time": "18:00",
   "group": "personal"
  },
  {
   "day": "sat",
   "time": "10:00",
   "group": "mat"
  },
  {
   "day": "sat",
   "time": "11:15",
   "group": "mat"
  },
  {
   "day": "sat",
   "time": "12:30",
   "group": "personal"
  }
 ],
 "prices": {
  "single": 20,
  "trial": 12,
  "personal": 50,
  "memberships": [
   {
    "classes": 4,
    "price": 68,
    "valid_days": 30
   },
   {
    "classes": 8,
    "price": 120,
    "valid_days": 45
   },
   {
    "classes": 12,
    "price": 165,
    "valid_days": 60
   }
  ],
  "note": "Цены примерные (демо), уточняются у студии."
 },
 "rules": {
  "booking_days": 14,
  "reminder_hours": 3,
  "cancel_hours": 8,
  "waitlist_hold_minutes": 30,
  "renew_warn_left": 1
 },
 "trial_form": {
  "experience": [
   "Никогда не занималась",
   "Немного пробовала",
   "Занимаюсь регулярно"
  ],
  "goals": [
   "Осанка и спина",
   "Тонус и сила",
   "Гибкость",
   "Просто попробовать"
  ]
 },
 "demo": {
  "_demo": "Только для DEMO_MODE=1: сколько мест занято демо-клиентками в каждом занятии, чтобы было видно «осталось 2 места» и заполненную группу.",
  "default_fill": {
   "mat": 3,
   "reformer": 2,
   "personal": 0
  },
  "fill": {
   "mon 09:00 mat": 2,
   "tue 19:00 mat": 4,
   "thu 19:00 mat": 6,
   "thu 20:15 reformer": 3,
   "sat 10:00 mat": 5,
   "sat 12:30 personal": 1
  },
  "clients": [
   "Анна (демо)",
   "Мария (демо)",
   "Ольга (демо)",
   "Елена (демо)",
   "Наталья (демо)",
   "Ирина (демо)",
   "Светлана (демо)",
   "Юлия (демо)"
  ]
 },
 "api_port": 8825
};
