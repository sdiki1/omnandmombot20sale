import re
from pathlib import Path

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{4,64}$")


def load_codes(path: Path) -> set[str]:
    codes: set[str] = set()
    invalid_lines: list[int] = []
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8-sig").splitlines(), start=1
    ):
        candidate = line.strip()
        if not candidate:
            continue
        if not CODE_RE.fullmatch(candidate) or not any(
            char.isdigit() for char in candidate
        ):
            invalid_lines.append(line_number)
            continue
        codes.add(candidate)
    if invalid_lines:
        lines = ", ".join(map(str, invalid_lines[:10]))
        suffix = "…" if len(invalid_lines) > 10 else ""
        raise ValueError(f"Invalid promo codes on lines: {lines}{suffix}")
    if not codes:
        raise ValueError(f"Promo code file is empty: {path}")
    return codes
