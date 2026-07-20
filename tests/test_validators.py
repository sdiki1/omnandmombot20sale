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


def test_reject_future_birth_date() -> None:
    assert (
        parse_child_data("София, 03.08.2027", today=date(2026, 7, 16)) is None
    )


def test_reject_wrong_format() -> None:
    assert parse_child_data("София 03.08.2024") is None

