from pathlib import Path

from app.catalog import COLLECTIONS, COLLECTIONS_BY_ID
from app.handlers import (
    age_keyboard,
    buy_keyboard,
    contact_keyboard,
    products_keyboard,
)
from app.texts import final_promo, promo, start_with_legal_links


def test_catalog_contains_all_products() -> None:
    assert len(COLLECTIONS) == 5
    assert sum(len(item.products) for item in COLLECTIONS) == 41
    assert len(COLLECTIONS_BY_ID) == 5
    assert all(
        product.url.startswith("https://ozon.ru/t/")
        for item in COLLECTIONS
        for product in item.products
    )
    assert all(
        1 <= len(product.title.split()) <= 3
        for item in COLLECTIONS
        for product in item.products
    )
    urls = [
        product.url for item in COLLECTIONS for product in item.products
    ]
    assert len(urls) == len(set(urls))


def test_every_collection_has_its_image() -> None:
    assert [item.image_path for item in COLLECTIONS] == [
        "igr1.png",
        "igr2.png",
        "igr3.png",
        "igr4.png",
        "igr5.png",
    ]
    assert all(Path(item.image_path).is_file() for item in COLLECTIONS)


def test_age_keyboard_contains_all_collections() -> None:
    keyboard = age_keyboard()
    assert len(keyboard.inline_keyboard) == 5
    assert keyboard.inline_keyboard[0][0].callback_data == "age:first"
    assert all(row[0].style == "danger" for row in keyboard.inline_keyboard)


def test_product_keyboard_contains_every_link() -> None:
    collection = COLLECTIONS[0]
    keyboard = products_keyboard(collection)
    assert [row[0].url for row in keyboard.inline_keyboard] == [
        product.url for product in collection.products
    ]
    assert [row[0].text for row in keyboard.inline_keyboard] == [
        f"🧸 {product.title}" for product in collection.products
    ]
    assert all(row[0].style == "danger" for row in keyboard.inline_keyboard)


def test_buy_button_is_red() -> None:
    button = buy_keyboard("https://ozon.ru/").inline_keyboard[0][0]

    assert button.style == "danger"


def test_promo_keyboard_contains_age_offer_button() -> None:
    keyboard = buy_keyboard(
        "https://ozon.ru/", include_age_offer=True
    ).inline_keyboard

    assert len(keyboard) == 2
    assert keyboard[1][0].text == "Получить подборку игрушек по возрастам"
    assert keyboard[1][0].callback_data == "show_age_offer"
    assert keyboard[1][0].style == "danger"


def test_final_message_repeats_promo_code() -> None:
    assert "PROMO123" in final_promo("PROMO123")


def test_promo_code_is_shown_as_quote() -> None:
    message = promo("A0112C1CB7D4")

    assert "<b>🎁 Ваш персональный промокод на скидку 20%:</b>" in message
    assert "<blockquote>A0112C1CB7D4</blockquote>" in message


def test_contact_button_is_green() -> None:
    button = contact_keyboard().keyboard[0][0]

    assert button.request_contact is True
    assert button.style == "success"


def test_start_message_contains_named_legal_hyperlinks() -> None:
    message = start_with_legal_links(
        "https://example.com/policy",
        "https://example.com/personal",
        "https://example.com/marketing",
    )

    assert '<a href="https://example.com/policy">политикой конфиденциальности</a>' in message
    assert '<a href="https://example.com/personal">обработкой персональных данных</a>' in message
    assert '<a href="https://example.com/marketing">получением сообщений от OM&amp;MOM</a>' in message
    assert "Документы:" not in message
