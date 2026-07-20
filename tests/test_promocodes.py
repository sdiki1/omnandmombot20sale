import pytest

from app.promocodes import load_codes


def test_load_codes_from_text_file(tmp_path) -> None:
    path = tmp_path / "promo.txt"
    path.write_text("CODE123\nCODE456\nCODE123\n", encoding="utf-8")

    assert load_codes(path) == {"CODE123", "CODE456"}


def test_reject_invalid_code(tmp_path) -> None:
    path = tmp_path / "promo.txt"
    path.write_text("CODE123\nне промокод\n", encoding="utf-8")

    with pytest.raises(ValueError, match="lines: 2"):
        load_codes(path)
