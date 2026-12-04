/* Brand data for the direct-automation emulator (insta/index.html).
   Pilates studio on Makayonka 12/1, room 310. No brand name is known: «Студия пилатеса на Макаёнка».
   Groups, times, seats and prices are demo placeholders, the same as bot/config.json. */
window.BRAND = {
  name: 'Пилатес на Макаёнка',
  handle: 'pilates_rajskaya_minsk',
  initials: 'П',
  category: 'Студия пилатеса · тренер Татьяна',
  city: 'Макаёнка',
  address: 'Минск, ул. Макаёнка 12/1, 3 этаж, каб. 310',
  phone: '+375 44 729-67-10',
  phoneTel: '+375447296710',
  rating: '5.0 в Google · 6 отзывов',
  hours: { text: 'по расписанию групп', open: 0, close: 24 },
  masters: ['тренер'],
  masterOnDuty: 'Татьяна',
  currency: 'BYN',
  priceNote: 'Цены примерные (демо).',

  links: {
    booking: '../site/#schedule',
    bot: '../bot/',
    back: '../'
  },

  classes: [
    { t: 'Занятие', short: 'Цена', keys: ['занят'] }
  ],

  services: [
    { id: 'trial', name: 'Пробное занятие', short: 'Пробное', keys: ['пробн', 'первый раз', 'попробовать', 'новичок'], p: [12], dur: '55 минут' },
    { id: 'mat', name: 'Мат-пилатес в группе', short: 'Мат-пилатес', keys: ['мат', 'групп', 'коврик'], p: [20], dur: '55 минут' },
    { id: 'reformer', name: 'Пилатес на реформере', short: 'Реформер', keys: ['реформер'], p: [20], dur: '55 минут' },
    { id: 'personal', name: 'Индивидуальное занятие', short: 'Индивидуально', keys: ['индивид', 'персонал', 'один на один'], p: [50], dur: '55 минут' },
    { id: 'sub8', name: 'Абонемент на 8 занятий', short: 'Абонемент 8', keys: ['абонем', '8 занят'], p: [120], dur: '45 дней' }
  ],

  times: ['09:00', '10:00', '11:15', '19:00', '20:15'],

  quick: ['Есть место во вторник в 19:00?', 'Сколько стоит абонемент?', 'Где вы находитесь?', 'Можно на пробное?'],

  intents: [
    {
      keys: ['есть место', 'место во', 'места во', 'мест во', 'свободн', 'вторник'],
      html: '<p>Вторник, 19:00, мат-пилатес: <b>осталось 2 места</b> из 6 👌</p>' +
        '<p>Записаться можно в нашем боте: там все группы и свободные места на неделю.</p>',
      buttons: [{ t: 'Записаться в Telegram-боте', href: '../bot/', ext: true }, { t: 'Расписание на сайте', href: '../site/#schedule', ext: true }]
    },
    {
      keys: ['где ', 'кабинет', '310', 'найти', 'вход', 'этаж'],
      html: '<p><b>Макаёнка 12/1</b>, бизнес-центр, <b>3 этаж, каб. 310</b>.</p>' +
        '<p>Метка на картах может стоять неточно: в боте маршрут по шагам с фото входа.</p>',
      buttons: [{ t: 'Маршрут в боте', href: '../bot/', ext: true }, { t: 'Карта на сайте', href: '../site/#find', ext: true }]
    }
  ],

  text: {
    priceAll: 'Цены (демо) 👇',
    priceDepends: '',
    priceBook: 'Записать? Свободные места видно в боте сразу.',
    hoursWho: 'Занятия идут ',
    photosChip: 'Как проходят занятия',
    photosIntro: 'Так выглядят занятия 👇',
    photosOutro: 'Фото-примеры. Здесь будут фото студии.',
    bookAsk: 'Куда записать? 🌿',
    clsAsk: 'Какой вариант?',
    clsLabel: 'Вариант',
    btnSite: 'Расписание на сайте',
    btnBot: 'Запись в Telegram-боте',
    afterBook: 'Напоминание за 3 часа и маршрут до каб. 310 придут в Telegram-боте.',
    commentAsk: 'Подскажу свободные места и цену 👇',
    leadsTitle: 'Заявок за вечер',
    onDuty: 'тренер ответит после занятия',
    confirmHello: ', здравствуйте!',
    pricePrefix: '',
    clsLower: false,
    asideH1: '«Есть место во вторник?» - ответ сразу',
    asideLead: 'Свободные места и ссылка на запись, пока Татьяна ведёт группу.',
    asideList: '<li><b>Места</b> в группе за 3 секунды</li><li><b>Ссылка</b> на запись в бота</li><li><b>Маршрут</b> до каб. 310</li>',
    asideHint: 'Нажмите «Смотреть сценарий». Демо, данные примерные.'
  },

  works: [
    { src: '../img/hero.jpg', cap: 'Сюда - фото студии (пока фото-пример)' },
    { src: '../img/mat.jpg', cap: 'Сюда - фото студии (пока фото-пример)' },
    { src: '../img/stretch.jpg', cap: 'Сюда - фото студии (пока фото-пример)' }
  ],

  story: {
    img: '../img/mat.jpg',
    text: 'Группа во вторник 19:00 · есть 2 места',
    service: 'mat',
    reply: 'Хочу во вторник!',
    cls: 0
  },

  post: {
    img: '../img/hero.jpg',
    caption: 'Пилатес в маленьких группах на Макаёнка. Свободные места и запись - в директ за пару секунд.',
    likes: 31,
    comments: [{ u: 'demo.client', t: 'Хочу попробовать 🙌' }],
    comment: 'цена?',
    service: 'trial'
  },

  demo: {
    start: '19:24',
    client: { name: 'Катя', handle: 'katya.demo', initials: 'К', phone: '+375 29 000-00-01' }
  },

  leads: [
    { name: 'Клиентка 1 (демо)', handle: 'client1.demo', initials: '1', src: 'direct', time: '19:02', svc: 'mat', cls: 0, day: 1, at: '19:00',
      phone: '+375 29 000-00-02', status: 'new', quote: 'Есть место в четверг?' },
    { name: 'Клиентка 2 (демо)', handle: 'client2.demo', initials: '2', src: 'comment', time: '18:40', svc: 'trial', cls: 0,
      status: 'new', quote: 'цена?', note: 'Получила цены в директ, пока без записи' },
    { name: 'Клиентка 3 (демо)', handle: 'client3.demo', initials: '3', src: 'story', time: '18:12', svc: 'mat', cls: 0, day: 2, at: '10:00',
      phone: '+375 44 000-00-03', status: 'ok', quote: 'Хочу во вторник!' }
  ]
};
