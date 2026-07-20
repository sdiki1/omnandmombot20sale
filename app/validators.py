import re
from dataclasses import dataclass
from datetime import date, datetime

PHONE_CLEANUP_RE = re.compile(r"[^\d+]")
NAME_RE = re.compile(r"^[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё '-]{0,79}$")


def normalize_phone(raw: str) -> str | None:
    value = PHONE_CLEANUP_RE.sub("", raw.strip())
    if value.startswith("00"):
        value = f"+{value[2:]}"
    if value.startswith("8") and len(value) == 11:
        value = f"+7{value[1:]}"
    if not value.startswith("+"):
        value = f"+{value}"
    digits = value[1:]
    if not digits.isdigit() or not 10 <= len(digits) <= 15:
        return None
    return value


@dataclass(frozen=True)
class ChildData:
    name: str
    birth_date: date


def parse_child_data(raw: str, today: date | None = None) -> ChildData | None:
    parts = [part.strip() for part in raw.rsplit(",", maxsplit=1)]
    if len(parts) != 2 or not NAME_RE.fullmatch(parts[0]):
        return None
    try:
        birth_date = datetime.strptime(parts[1], "%d.%m.%Y").date()
    except ValueError:
        return None
    current_date = today or date.today()
    if birth_date > current_date or birth_date.year < current_date.year - 18:
        return None
    return ChildData(name=parts[0], birth_date=birth_date)

