from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import aiosqlite


@dataclass(frozen=True)
class Registration:
    phone: str
    child_name: str
    child_birth_date: date
    promo_code: str


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    async def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(
                """
                PRAGMA journal_mode = WAL;
                CREATE TABLE IF NOT EXISTS users (
                    telegram_id INTEGER PRIMARY KEY,
                    username TEXT,
                    referral_source TEXT,
                    phone TEXT,
                    child_name TEXT,
                    child_birth_date TEXT,
                    promo_code TEXT UNIQUE,
                    consent_at TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS promo_codes (
                    code TEXT PRIMARY KEY,
                    assigned_to INTEGER UNIQUE REFERENCES users(telegram_id),
                    assigned_at TEXT
                );
                """
            )
            cursor = await db.execute("PRAGMA table_info(users)")
            columns = {row[1] for row in await cursor.fetchall()}
            if "referral_source" not in columns:
                await db.execute(
                    "ALTER TABLE users ADD COLUMN referral_source TEXT"
                )
            await db.commit()

    async def save_referral(self, telegram_id: int, source: str) -> None:
        """Store first-touch attribution without overwriting an earlier source."""
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO users(telegram_id, referral_source)
                VALUES (?, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    referral_source = COALESCE(users.referral_source, excluded.referral_source),
                    updated_at = CURRENT_TIMESTAMP
                """,
                (telegram_id, source),
            )
            await db.commit()

    async def import_codes(self, codes: set[str]) -> int:
        if not codes:
            return 0
        async with aiosqlite.connect(self.path) as db:
            before = db.total_changes
            await db.executemany(
                "INSERT OR IGNORE INTO promo_codes(code) VALUES (?)",
                ((code,) for code in sorted(codes)),
            )
            await db.commit()
            return db.total_changes - before

    async def sync_available_codes(self, codes: set[str]) -> tuple[int, int]:
        """Make unassigned codes match the file, preserving already issued codes."""
        if not codes:
            raise ValueError("Refusing to synchronize an empty promo code set")
        async with aiosqlite.connect(self.path, isolation_level=None) as db:
            await db.execute("BEGIN IMMEDIATE")
            try:
                await db.execute(
                    "CREATE TEMP TABLE current_codes(code TEXT PRIMARY KEY)"
                )
                await db.executemany(
                    "INSERT INTO current_codes(code) VALUES (?)",
                    ((code,) for code in sorted(codes)),
                )
                cursor = await db.execute(
                    """
                    DELETE FROM promo_codes
                    WHERE assigned_to IS NULL
                      AND code NOT IN (SELECT code FROM current_codes)
                    """
                )
                removed = cursor.rowcount
                cursor = await db.execute(
                    """
                    INSERT OR IGNORE INTO promo_codes(code)
                    SELECT code FROM current_codes
                    """
                )
                added = cursor.rowcount
                await db.commit()
                return added, removed
            except Exception:
                await db.rollback()
                raise

    async def save_phone(
        self, telegram_id: int, username: str | None, phone: str
    ) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO users(telegram_id, username, phone, consent_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    username = excluded.username,
                    phone = excluded.phone,
                    consent_at = COALESCE(users.consent_at, CURRENT_TIMESTAMP),
                    updated_at = CURRENT_TIMESTAMP
                """,
                (telegram_id, username, phone),
            )
            await db.commit()

    async def get_registration(self, telegram_id: int) -> Registration | None:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT phone, child_name, child_birth_date, promo_code
                FROM users
                WHERE telegram_id = ? AND promo_code IS NOT NULL
                """,
                (telegram_id,),
            )
            row = await cursor.fetchone()
        if not row:
            return None
        return Registration(
            phone=row[0],
            child_name=row[1],
            child_birth_date=date.fromisoformat(row[2]),
            promo_code=row[3],
        )

    async def register_child_and_assign_code(
        self, telegram_id: int, child_name: str, birth_date: date
    ) -> str | None:
        async with aiosqlite.connect(self.path, isolation_level=None) as db:
            await db.execute("BEGIN IMMEDIATE")
            try:
                cursor = await db.execute(
                    "SELECT promo_code FROM users WHERE telegram_id = ?",
                    (telegram_id,),
                )
                row = await cursor.fetchone()
                if not row:
                    await db.rollback()
                    return None
                if row[0]:
                    await db.commit()
                    return str(row[0])

                cursor = await db.execute(
                    """
                    SELECT code FROM promo_codes
                    WHERE assigned_to IS NULL
                    ORDER BY code
                    LIMIT 1
                    """
                )
                code_row = await cursor.fetchone()
                if not code_row:
                    await db.rollback()
                    return None
                code = str(code_row[0])
                await db.execute(
                    """
                    UPDATE promo_codes
                    SET assigned_to = ?, assigned_at = CURRENT_TIMESTAMP
                    WHERE code = ? AND assigned_to IS NULL
                    """,
                    (telegram_id, code),
                )
                await db.execute(
                    """
                    UPDATE users SET
                        child_name = ?,
                        child_birth_date = ?,
                        promo_code = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE telegram_id = ?
                    """,
                    (child_name, birth_date.isoformat(), code, telegram_id),
                )
                await db.commit()
                return code
            except Exception:
                await db.rollback()
                raise

    async def stats(self) -> tuple[int, int]:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT
                    COUNT(*) FILTER (WHERE assigned_to IS NULL),
                    COUNT(*) FILTER (WHERE assigned_to IS NOT NULL)
                FROM promo_codes
                """
            )
            row = await cursor.fetchone()
        return (int(row[0]), int(row[1])) if row else (0, 0)

    async def referral_stats(self) -> dict[str, int]:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT referral_source, COUNT(*)
                FROM users
                WHERE referral_source IS NOT NULL
                GROUP BY referral_source
                ORDER BY referral_source
                """
            )
            rows = await cursor.fetchall()
        return {str(source): int(count) for source, count in rows}

    async def reset_user(self, telegram_id: int) -> str | None:
        """Delete a user and return their issued promo code to the pool."""
        async with aiosqlite.connect(self.path, isolation_level=None) as db:
            await db.execute("BEGIN IMMEDIATE")
            try:
                cursor = await db.execute(
                    "SELECT promo_code FROM users WHERE telegram_id = ?",
                    (telegram_id,),
                )
                row = await cursor.fetchone()
                if not row:
                    await db.rollback()
                    return None
                promo_code = str(row[0]) if row[0] else None
                await db.execute(
                    """
                    UPDATE promo_codes
                    SET assigned_to = NULL, assigned_at = NULL
                    WHERE assigned_to = ?
                    """,
                    (telegram_id,),
                )
                await db.execute(
                    "DELETE FROM users WHERE telegram_id = ?",
                    (telegram_id,),
                )
                await db.commit()
                return promo_code
            except Exception:
                await db.rollback()
                raise
