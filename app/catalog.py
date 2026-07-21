from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    title: str
    url: str


@dataclass(frozen=True)
class AgeCollection:
    callback_id: str
    image_path: str
    button_text: str
    title: str
    description: str
    products: tuple[Product, ...]


COLLECTIONS = (
    AgeCollection(
        callback_id="first",
        image_path="igr1.png",
        button_text="Первые игрушки 0–9 месяцев",
        title="Первые игрушки малыша 0–9 месяцев",
        description=(
            "Развиваем мелкую моторику, навык захвата предметов, зрительные, "
            "слуховые и сенсорные навыки."
        ),
        products=(
            Product("Подвеска – ёжик", "https://ozon.ru/t/l1QoPui"),
            Product("Подвеска – лама", "https://ozon.ru/t/UuM4mvp"),
            Product("Подвеска – осьминог", "https://ozon.ru/t/fBcsogm"),
            Product("Подвеска – гусеница", "https://ozon.ru/t/Rhd798c"),
            Product("Подвеска – фламинго", "https://ozon.ru/t/D4LtTtJ"),
            Product("Набор 3 погремушек", "https://ozon.ru/t/dwh1kWm"),
            Product("Прорезыватель зайка", "https://ozon.ru/t/sXxZIp7"),
            Product("Погремушки Монтессори", "https://ozon.ru/t/GANIiZ2"),
            Product("Погремушки Монтессори", "https://ozon.ru/t/j7911na"),
            Product("Погремушка-тянучка ёжик", "https://ozon.ru/t/3Ql7nFa"),
            Product("Грызунок-тянучка", "https://ozon.ru/t/sXxVblX"),
            Product("Музыкальные погремушки", "https://ozon.ru/t/BSFXA62"),
        ),
    ),
    AgeCollection(
        callback_id="second",
        image_path="igr2.png",
        button_text="Вторые игрушки 6–12 месяцев",
        title="Вторые игрушки малыша 6–12 месяцев",
        description=(
            "Развиваем мелкую и крупную моторику, сенсорные навыки, проявляем "
            "познавательную активность."
        ),
        products=(
            Product("Музыкальный телефончик", "https://ozon.ru/t/WcfA1ew"),
            Product("Барабан-сортер", "https://ozon.ru/t/CrKRD0A"),
            Product("Жирафик-каталка", "https://ozon.ru/t/J52H0wk"),
            Product("Погремушка-неваляшка", "https://ozon.ru/t/1fWN97K"),
            Product("Бизиборд-пианино", "https://ozon.ru/t/5DzMzYp"),
        ),
    ),
    AgeCollection(
        callback_id="third",
        image_path="igr3.png",
        button_text="Третьи игрушки 9–18 месяцев",
        title="Третьи игрушки малыша 9–18 месяцев",
        description=(
            "Развиваем мелкую и крупную моторику, логику и мышление, проявляем "
            "познавательную активность, манипулируем предметами самостоятельно."
        ),
        products=(
            Product("Утка с утятами", "https://ozon.ru/t/1fWvAV9"),
            Product("Бизиборд Ферма", "https://ozon.ru/t/uknP3gG"),
            Product("Бизиборд Дино-столик", "https://ozon.ru/t/qtyCPkb"),
            Product("Музыкальный бизи-куб", "https://ozon.ru/t/a8mO3q4"),
            Product("Краб с шариком", "https://ozon.ru/t/9o7WczG"),
            Product("Пожарная машинка", "https://ozon.ru/t/TOHDu19"),
            Product("Грузовичок", "https://ozon.ru/t/qtyC9wT"),
            Product("Экскаватор", "https://ozon.ru/t/hiwGxf9"),
            Product("Бетономешалка", "https://ozon.ru/t/mU8qPvr"),
            Product("Водная станция", "https://ozon.ru/t/dwhoJKY"),
            Product("Водная горка Дино", "https://ozon.ru/t/cFBYm4D"),
            Product("Крабик для купания", "https://ozon.ru/t/gmaHt98"),
        ),
    ),
    AgeCollection(
        callback_id="fourth",
        image_path="igr4.png",
        button_text="Четвёртые игрушки 1–2 года",
        title="Четвёртые игрушки малыша 12–24 месяцев",
        description=(
            "Развиваем логику, мышление, память, внимание, речь и восприятие."
        ),
        products=(
            Product("Магнитная рыбалка", "https://ozon.ru/t/CrK3WUW"),
            Product("Овощи и фрукты", "https://ozon.ru/t/7GofbqK"),
            Product("Сортер Павлины", "https://ozon.ru/t/7Gof8PK"),
            Product("Магнитная азбука", "https://ozon.ru/t/WcfI2CO"),
        ),
    ),
    AgeCollection(
        callback_id="fifth",
        image_path="igr5.png",
        button_text="Пятые игрушки 2–4 года",
        title="Пятые игрушки малыша 2–4 года",
        description=(
            "Развиваем социальные навыки, осваиваем сюжетно-ролевые игры, "
            "мышление и логику."
        ),
        products=(
            Product("Юный стилист", "https://ozon.ru/t/l1QiXvd"),
            Product("Игровой набор Пикник", "https://ozon.ru/t/1fWvaae"),
            Product("Детский пылесос", "https://ozon.ru/t/ivEAUTw"),
            Product("Юный доктор", "https://ozon.ru/t/EIvsHsC"),
            Product("Детский блендер", "https://ozon.ru/t/IY0XMUQ"),
            Product("Детская кофемашина", "https://ozon.ru/t/ivEAqED"),
            Product("Детский миксер", "https://ozon.ru/t/hiwGH1D"),
            Product("Автодорога для машинок", "https://ozon.ru/t/1fWeZ9m"),
        ),
    ),
)

COLLECTIONS_BY_ID = {item.callback_id: item for item in COLLECTIONS}
