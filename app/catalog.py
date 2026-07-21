from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    title: str
    url: str


@dataclass(frozen=True)
class AgeCollection:
    callback_id: str
    button_text: str
    title: str
    description: str
    products: tuple[Product, ...]


COLLECTIONS = (
    AgeCollection(
        callback_id="first",
        button_text="Первые игрушки 0–9 месяцев",
        title="Первые игрушки малыша 0–9 месяцев",
        description=(
            "Развиваем мелкую моторику, навык захвата предметов, зрительные, "
            "слуховые и сенсорные навыки."
        ),
        products=(
            Product("Погремушка-фламинго", "https://ozon.ru/t/l1QoPui"),
            Product("Погремушка-ёжик", "https://ozon.ru/t/UuM4mvp"),
            Product("Подвеска-жираф", "https://ozon.ru/t/fBcsogm"),
            Product("Подвеска-лама", "https://ozon.ru/t/Rhd798c"),
            Product("Мягкие погремушки", "https://ozon.ru/t/D4LtTtJ"),
            Product("Подвески-зайчики", "https://ozon.ru/t/dwh1kWm"),
            Product("Прорезыватель-гриб", "https://ozon.ru/t/sXxZIp7"),
            Product("Прорезыватель-зайчик", "https://ozon.ru/t/GANIiZ2"),
            Product("Набор погремушек", "https://ozon.ru/t/j7911na"),
            Product("Музыкальные погремушки", "https://ozon.ru/t/3Ql7nFa"),
            Product("Музыкальный коврик", "https://ozon.ru/t/sXxVblX"),
            Product("Погремушка-жираф", "https://ozon.ru/t/BSFXA62"),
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
        products=(
            Product("Музыкальный телефон", "https://ozon.ru/t/WcfA1ew"),
            Product("Барабан-сортер", "https://ozon.ru/t/CrKRD0A"),
            Product("Пирамидка-змейка", "https://ozon.ru/t/J52H0wk"),
            Product("Музыкальный динозавр", "https://ozon.ru/t/1fWN97K"),
            Product("Игровой бизиборд", "https://ozon.ru/t/5DzMzYp"),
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
        products=(
            Product("Магнитные утята", "https://ozon.ru/t/1fWvAV9"),
            Product("Бизиборд с машинками", "https://ozon.ru/t/uknP3gG"),
            Product("Столик-бизиборд", "https://ozon.ru/t/qtyCPkb"),
            Product("Большой бизикуб", "https://ozon.ru/t/a8mO3q4"),
            Product("Музыкальный краб", "https://ozon.ru/t/9o7WczG"),
            Product("Музыкальный грузовичок", "https://ozon.ru/t/TOHDu19"),
            Product("Набор машинок", "https://ozon.ru/t/qtyC9wT"),
            Product("Пожарная машинка", "https://ozon.ru/t/hiwGxf9"),
            Product("Экскаватор-машинка", "https://ozon.ru/t/mU8qPvr"),
            Product("Вертолёт-светомузыка", "https://ozon.ru/t/dwhoJKY"),
            Product("Инерционные машинки", "https://ozon.ru/t/cFBYm4D"),
            Product("Водяная горка", "https://ozon.ru/t/gmaHt98"),
        ),
    ),
    AgeCollection(
        callback_id="fourth",
        button_text="Четвёртые игрушки 1–2 года",
        title="Четвёртые игрушки малыша 12–24 месяцев",
        description=(
            "Развиваем логику, мышление, память, внимание, речь и восприятие."
        ),
        products=(
            Product("Игровой урожай", "https://ozon.ru/t/CrK3WUW"),
            Product("Сортер-гусеницы", "https://ozon.ru/t/7GofbqK"),
            Product("Сортер-конфетти", "https://ozon.ru/t/7Gof8PK"),
            Product("Магнитная азбука", "https://ozon.ru/t/WcfI2CO"),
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
        products=(
            Product("Детский пылесос", "https://ozon.ru/t/l1QiXvd"),
            Product("Набор для пикника", "https://ozon.ru/t/1fWvaae"),
            Product("Набор для уборки", "https://ozon.ru/t/ivEAUTw"),
            Product("Детский фен", "https://ozon.ru/t/EIvsHsC"),
            Product("Набор доктора", "https://ozon.ru/t/IY0XMUQ"),
            Product("Капсульная кофемашина", "https://ozon.ru/t/ivEAqED"),
            Product("Кофемашина с пеной", "https://ozon.ru/t/hiwGH1D"),
        ),
    ),
)

COLLECTIONS_BY_ID = {item.callback_id: item for item in COLLECTIONS}
