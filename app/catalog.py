from dataclasses import dataclass


@dataclass(frozen=True)
class AgeCollection:
    callback_id: str
    button_text: str
    title: str
    description: str
    product_urls: tuple[str, ...]


COLLECTIONS = (
    AgeCollection(
        callback_id="first",
        button_text="Первые игрушки 0–9 месяцев",
        title="Первые игрушки малыша 0–9 месяцев",
        description=(
            "Развиваем мелкую моторику, навык захвата предметов, зрительные, "
            "слуховые и сенсорные навыки."
        ),
        product_urls=(
            "https://ozon.ru/t/l1QoPui",
            "https://ozon.ru/t/UuM4mvp",
            "https://ozon.ru/t/fBcsogm",
            "https://ozon.ru/t/Rhd798c",
            "https://ozon.ru/t/D4LtTtJ",
            "https://ozon.ru/t/dwh1kWm",
            "https://ozon.ru/t/sXxZIp7",
            "https://ozon.ru/t/GANIiZ2",
            "https://ozon.ru/t/j7911na",
            "https://ozon.ru/t/3Ql7nFa",
            "https://ozon.ru/t/sXxVblX",
            "https://ozon.ru/t/BSFXA62",
        ),
    ),
    AgeCollection(
        callback_id="second",
        button_text="Вторые игрушки 6–12 месяцев",
        title="Вторые игрушки малыша 6–12 месяцев",
        description=(
            "Развиваем мелкую и крупную моторику, сенсорные навыки, проявляем "
            "познавательную активность."
        ),
        product_urls=(
            "https://ozon.ru/t/WcfA1ew",
            "https://ozon.ru/t/CrKRD0A",
            "https://ozon.ru/t/J52H0wk",
            "https://ozon.ru/t/1fWN97K",
            "https://ozon.ru/t/5DzMzYp",
        ),
    ),
    AgeCollection(
        callback_id="third",
        button_text="Третьи игрушки 9–18 месяцев",
        title="Третьи игрушки малыша 9–18 месяцев",
        description=(
            "Развиваем мелкую и крупную моторику, логику и мышление, проявляем "
            "познавательную активность, манипулируем предметами самостоятельно."
        ),
        product_urls=(
            "https://ozon.ru/t/1fWvAV9",
            "https://ozon.ru/t/uknP3gG",
            "https://ozon.ru/t/qtyCPkb",
            "https://ozon.ru/t/a8mO3q4",
            "https://ozon.ru/t/9o7WczG",
            "https://ozon.ru/t/TOHDu19",
            "https://ozon.ru/t/qtyC9wT",
            "https://ozon.ru/t/hiwGxf9",
            "https://ozon.ru/t/mU8qPvr",
            "https://ozon.ru/t/dwhoJKY",
            "https://ozon.ru/t/cFBYm4D",
            "https://ozon.ru/t/gmaHt98",
        ),
    ),
    AgeCollection(
        callback_id="fourth",
        button_text="Четвёртые игрушки 1–2 года",
        title="Четвёртые игрушки малыша 12–24 месяцев",
        description=(
            "Развиваем логику, мышление, память, внимание, речь и восприятие."
        ),
        product_urls=(
            "https://ozon.ru/t/CrK3WUW",
            "https://ozon.ru/t/7GofbqK",
            "https://ozon.ru/t/7Gof8PK",
            "https://ozon.ru/t/WcfI2CO",
        ),
    ),
    AgeCollection(
        callback_id="fifth",
        button_text="Пятые игрушки 2–4 года",
        title="Пятые игрушки малыша 2–4 года",
        description=(
            "Развиваем социальные навыки, осваиваем сюжетно-ролевые игры, "
            "мышление и логику."
        ),
        product_urls=(
            "https://ozon.ru/t/l1QiXvd",
            "https://ozon.ru/t/1fWvaae",
            "https://ozon.ru/t/ivEAUTw",
            "https://ozon.ru/t/EIvsHsC",
            "https://ozon.ru/t/IY0XMUQ",
            "https://ozon.ru/t/ivEAqED",
            "https://ozon.ru/t/hiwGH1D",
        ),
    ),
)

COLLECTIONS_BY_ID = {item.callback_id: item for item in COLLECTIONS}

