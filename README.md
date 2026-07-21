# Telegram-бот OM&MOM

Бот регистрирует телефон и данные ребёнка, затем один раз выдаёт пользователю
уникальный промокод из локального файла `promo.txt`. Под сообщением с промокодом
можно сразу запросить подборку игрушек; если кнопку не нажать, подборка придёт
автоматически через три минуты. Пользователь может открыть одну из пяти возрастных
подборок с тематическим изображением и прямыми ссылками на товары Ozon. В
финальном сообщении бот повторяет персональный промокод пользователя.

## Запуск

Нужны Python 3.11+ и токен бота от `@BotFather`.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
```

Заполните как минимум `BOT_TOKEN` и реальную ссылку магазина `OZON_URL`, затем:

```bash
python -m app
```

При старте бот синхронизирует доступные промокоды из `promo.txt` с SQLite.
Один промокод должен находиться на одной строке. Выдача выполняется в транзакции,
уже назначенный пользователю код повторно возвращается по `/start`. Если файл
временно недоступен или содержит ошибку, бот использует запас кодов в SQLite.

Ссылки `PRIVACY_POLICY_URL`, `PERSONAL_DATA_POLICY_URL` и
`MARKETING_CONSENT_URL` встроены в соответствующие фразы последнего абзаца
стартового сообщения.

`ADMIN_TELEGRAM_IDS` принимает Telegram ID администраторов через запятую.
Команда `/stats` показывает число доступных и выданных кодов, а также количество
первых входов по меткам `katya`, `lena` и `liza`.

Чтобы удалить тестового пользователя и вернуть его промокод в доступный пул,
укажите числовой Telegram ID:

```bash
docker compose exec bot python -m app.admin reset-user 123456789
```

Реферальные ссылки:

- Катя: `https://t.me/skidka_omnandmom_bot?start=katya`
- Лена: `https://t.me/skidka_omnandmom_bot?start=lena`
- Лиза: `https://t.me/skidka_omnandmom_bot?start=liza`
- Без метки (`undefined`): `https://t.me/skidka_omnandmom_bot`

## Docker

```bash
docker build -t omnandmom-bot .
docker run --env-file .env -v omnandmom-data:/app/data omnandmom-bot
```

## Docker Compose

После заполнения `.env` запустите бота в фоне:

```bash
docker compose up -d --build
```

Просмотр логов и остановка:

```bash
docker compose logs -f bot
docker compose down
```

SQLite хранится в постоянном volume `bot-data`. Файл `promo.txt` подключается
в контейнер напрямую, поэтому после изменения промокодов достаточно перезапустить
бота без пересборки образа:

```bash
docker compose restart bot
```

Запускайте только один экземпляр бота с одной локальной SQLite-базой. Для
нескольких реплик потребуется общая база данных (например, PostgreSQL).

## Проверка

```bash
pytest
```
