from app.catalog import COLLECTIONS, COLLECTIONS_BY_ID
from app.handlers import age_keyboard, products_keyboard
from app.texts import final_promo


def test_catalog_contains_all_products() -> None:
    assert len(COLLECTIONS) == 5
    assert sum(len(item.product_urls) for item in COLLECTIONS) == 40
    assert len(COLLECTIONS_BY_ID) == 5
    assert all(url.startswith("https://ozon.ru/t/") for item in COLLECTIONS for url in item.product_urls)


def test_age_keyboard_contains_all_collections() -> None:
    keyboard = age_keyboard()
    assert len(keyboard.inline_keyboard) == 5
    assert keyboard.inline_keyboard[0][0].callback_data == "age:first"


def test_product_keyboard_contains_every_link() -> None:
    collection = COLLECTIONS[0]
    keyboard = products_keyboard(collection)
    assert [row[0].url for row in keyboard.inline_keyboard] == list(collection.product_urls)


def test_final_message_repeats_promo_code() -> None:
    assert "PROMO123" in final_promo("PROMO123")
