from datetime import date

from app.validators import normalize_phone, parse_child_data


def test_normalize_russian_phone() -> None:
    assert normalize_phone("8 (999) 123-45-67") == "+79991234567"


def test_reject_short_phone() -> None:
    assert normalize_phone("123") is None


def test_parse_child() -> None:
    child = parse_child_data("София, 03.08.2024", today=date(2026, 7, 16))
    assert child is not None
    assert child.name == "София"
    assert child.birth_date == date(2024, 8, 3)


def test_accept_any_date_after_1900() -> None:
    old_date = parse_child_data("София, 03.08.1901", today=date(2026, 7, 16))
    future_date = parse_child_data(
        "София, 03.08.2027", today=date(2026, 7, 16)
    )

    assert old_date is not None
    assert old_date.birth_date == date(1901, 8, 3)
    assert future_date is not None


def test_reject_date_from_1900_or_earlier() -> None:
    assert (
        parse_child_data("София, 03.08.1900", today=date(2026, 7, 16)) is None
    )


def test_accept_name_without_comma() -> None:
    child = parse_child_data("София 03.08.2024", today=date(2026, 7, 16))
    assert child is not None
    assert child.name == "София"


def test_accept_date_before_name() -> None:
    child = parse_child_data("03/08/2024 София", today=date(2026, 7, 16))
    assert child is not None
    assert child.name == "София"
    assert child.birth_date == date(2024, 8, 3)


def test_ignore_extra_words() -> None:
    child = parse_child_data(
        "Меня зовут София, родилась 3-8-2024",
        today=date(2026, 7, 16),
    )
    assert child is not None
    assert child.name == "София"


def test_accept_two_digit_year_and_latin_name() -> None:
    child = parse_child_data("My name is Sofia 3.8.24", today=date(2026, 7, 16))
    assert child is not None
    assert child.name == "Sofia"
    assert child.birth_date == date(2024, 8, 3)


def test_reject_message_without_name() -> None:
    assert parse_child_data("03.08.2024", today=date(2026, 7, 16)) is None


def test_reject_message_without_date() -> None:
    assert parse_child_data("Меня зовут София", today=date(2026, 7, 16)) is None


def test_reject_invalid_calendar_date() -> None:
    assert parse_child_data("София 31.02.2024", today=date(2026, 7, 16)) is None
