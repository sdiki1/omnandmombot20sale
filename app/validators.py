import re
from dataclasses import dataclass
from datetime import date

PHONE_CLEANUP_RE = re.compile(r"[^\d+]")
DATE_RE = re.compile(
    r"(?<!\d)(?P<day>\d{1,2})(?P<separator>[./-])"
    r"(?P<month>\d{1,2})(?P=separator)(?P<year>\d{2}|\d{4})(?!\d)"
)
WORD_RE = re.compile(r"[A-Za-zА-Яа-яЁё]{2,}")
IGNORED_NAME_WORDS = {
    "а",
    "в",
    "дата",
    "день",
    "дочка",
    "ее",
    "её",
    "зовут",
    "имя",
    "is",
    "его",
    "меня",
    "месяц",
    "мой",
    "моё",
    "my",
    "name",
    "наш",
    "наша",
    "ребенка",
    "ребёнка",
    "ребенок",
    "ребёнок",
    "родилась",
    "родился",
    "рождения",
    "сын",
    "это",
    "я",
}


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
    current_date = today or date.today()
    date_match: re.Match[str] | None = None
    birth_date: date | None = None
    for candidate in DATE_RE.finditer(raw):
        year = int(candidate.group("year"))
        if year < 100:
            year += 2000
        try:
            parsed_date = date(
                year,
                int(candidate.group("month")),
                int(candidate.group("day")),
            )
        except ValueError:
            continue
        if (
            parsed_date <= current_date
            and parsed_date.year >= current_date.year - 18
        ):
            date_match = candidate
            birth_date = parsed_date
            break
    if date_match is None or birth_date is None:
        return None

    text_without_date = (
        raw[: date_match.start()] + " " + raw[date_match.end() :]
    )
    name = next(
        (
            match.group()
            for match in WORD_RE.finditer(text_without_date)
            if match.group().casefold() not in IGNORED_NAME_WORDS
        ),
        None,
    )
    if name is None:
        return None
    return ChildData(name=name, birth_date=birth_date)
