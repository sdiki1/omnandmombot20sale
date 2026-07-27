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


@dataclass(frozen=True)
class AdminUser:
    telegram_id: int
    platform: str
    username: str | None
    referral_source: str | None
    phone: str | None
    child_name: str | None
    child_birth_date: str | None
    promo_code: str | None
    consent_at: str | None
    created_at: str


@dataclass(frozen=True)
class UserEvent:
    id: int
    telegram_id: int
    event_type: str
    title: str
    details: str | None
    created_at: str


@dataclass(frozen=True)
class ReferralLink:
    slug: str
    name: str
    active: bool
    created_at: str
    visitors: int
    phones: int
    registered: int


@dataclass(frozen=True)
class Broadcast:
    id: int
    text: str
    media_type: str | None
    media_path: str | None
    button_text: str | None
    button_url: str | None
    audience_source: str | None
    audience_segment: str
    status: str
    total: int
    sent: int
    failed: int
    created_at: str


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    @staticmethod
    def storage_user_id(user_id: int, platform: str = "telegram") -> int:
        return -abs(user_id) if platform == "vk" else abs(user_id)

    async def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(
                """
                PRAGMA journal_mode = WAL;
                CREATE TABLE IF NOT EXISTS users (
                    telegram_id INTEGER PRIMARY KEY,
                    platform TEXT NOT NULL DEFAULT 'telegram',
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
                CREATE TABLE IF NOT EXISTS broadcasts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL DEFAULT '',
                    media_type TEXT,
                    media_path TEXT,
                    button_text TEXT,
                    button_url TEXT,
                    audience_source TEXT,
                    audience_segment TEXT NOT NULL DEFAULT 'all',
                    status TEXT NOT NULL DEFAULT 'queued',
                    total INTEGER NOT NULL DEFAULT 0,
                    sent INTEGER NOT NULL DEFAULT 0,
                    failed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    started_at TEXT,
                    completed_at TEXT
                );
                CREATE TABLE IF NOT EXISTS broadcast_deliveries (
                    broadcast_id INTEGER NOT NULL REFERENCES broadcasts(id),
                    telegram_id INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    error TEXT,
                    sent_at TEXT,
                    PRIMARY KEY (broadcast_id, telegram_id)
                );
                CREATE TABLE IF NOT EXISTS user_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    details TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_user_events_user_created
                    ON user_events(telegram_id, created_at DESC, id DESC);
                CREATE TABLE IF NOT EXISTS referral_links (
                    slug TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            await db.executemany(
                """
                INSERT OR IGNORE INTO referral_links(slug, name)
                VALUES (?, ?)
                """,
                (("katya", "Катя"), ("lena", "Лена"), ("liza", "Лиза")),
            )
            await db.execute(
                """
                INSERT OR IGNORE INTO referral_links(slug, name)
                SELECT DISTINCT referral_source, referral_source
                FROM users
                WHERE referral_source IS NOT NULL
                  AND referral_source != 'undefined'
                """
            )
            cursor = await db.execute("PRAGMA table_info(users)")
            columns = {row[1] for row in await cursor.fetchall()}
            if "referral_source" not in columns:
                await db.execute(
                    "ALTER TABLE users ADD COLUMN referral_source TEXT"
                )
            if "platform" not in columns:
                await db.execute(
                    "ALTER TABLE users ADD COLUMN platform "
                    "TEXT NOT NULL DEFAULT 'telegram'"
                )
            await db.execute(
                "UPDATE users SET platform = 'telegram' WHERE platform IS NULL"
            )
            vk_table = await db.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'vk_users'"
            )
            if await vk_table.fetchone():
                await db.execute(
                    """
                    INSERT OR IGNORE INTO users(
                        telegram_id, platform, referral_source, phone,
                        child_name, child_birth_date, promo_code, consent_at,
                        created_at, updated_at
                    )
                    SELECT -ABS(vk_id), 'vk', referral_source, phone,
                           child_name, child_birth_date, promo_code, consent_at,
                           created_at, updated_at
                    FROM vk_users
                    """
                )
                await db.execute("DROP TABLE vk_users")
            cursor = await db.execute("PRAGMA table_info(broadcasts)")
            broadcast_columns = {row[1] for row in await cursor.fetchall()}
            if "audience_segment" not in broadcast_columns:
                await db.execute(
                    "ALTER TABLE broadcasts ADD COLUMN audience_segment "
                    "TEXT NOT NULL DEFAULT 'all'"
                )
            await db.commit()

    async def save_referral(
        self, telegram_id: int, source: str, platform: str = "telegram"
    ) -> None:
        """Store first-touch attribution without overwriting an earlier source."""
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO users(telegram_id, platform, referral_source)
                VALUES (?, ?, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    referral_source = COALESCE(users.referral_source, excluded.referral_source),
                    updated_at = CURRENT_TIMESTAMP
                """,
                (self.storage_user_id(telegram_id, platform), platform, source),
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
        self, telegram_id: int, username: str | None, phone: str,
        platform: str = "telegram",
    ) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO users(telegram_id, platform, username, phone, consent_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    username = excluded.username,
                    phone = excluded.phone,
                    consent_at = COALESCE(users.consent_at, CURRENT_TIMESTAMP),
                    updated_at = CURRENT_TIMESTAMP
                """,
                (self.storage_user_id(telegram_id, platform), platform, username, phone),
            )
            await db.commit()

    async def get_registration(
        self, telegram_id: int, platform: str = "telegram"
    ) -> Registration | None:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT phone, child_name, child_birth_date, promo_code
                FROM users
                WHERE telegram_id = ? AND promo_code IS NOT NULL
                """,
                (self.storage_user_id(telegram_id, platform),),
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
        self, telegram_id: int, child_name: str, birth_date: date,
        platform: str = "telegram",
    ) -> str | None:
        storage_id = self.storage_user_id(telegram_id, platform)
        async with aiosqlite.connect(self.path, isolation_level=None) as db:
            await db.execute("BEGIN IMMEDIATE")
            try:
                cursor = await db.execute(
                    "SELECT promo_code FROM users WHERE telegram_id = ?",
                    (storage_id,),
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
                    await db.execute(
                        """
                        UPDATE users SET
                            child_name = ?,
                            child_birth_date = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE telegram_id = ?
                        """,
                        (child_name, birth_date.isoformat(), storage_id),
                    )
                    await db.commit()
                    return None
                code = str(code_row[0])
                await db.execute(
                    """
                    UPDATE promo_codes
                    SET assigned_to = ?, assigned_at = CURRENT_TIMESTAMP
                    WHERE code = ? AND assigned_to IS NULL
                    """,
                    (storage_id, code),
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
                    (child_name, birth_date.isoformat(), code, storage_id),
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

    async def create_referral_link(self, slug: str, name: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO referral_links(slug, name) VALUES (?, ?)",
                (slug, name),
            )
            await db.commit()

    async def referral_link_is_active(self, slug: str) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                "SELECT 1 FROM referral_links WHERE slug = ? AND active = 1",
                (slug,),
            )
            return await cursor.fetchone() is not None

    async def referral_links(self) -> list[ReferralLink]:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT r.slug, r.name, r.active, r.created_at,
                       COUNT(u.telegram_id),
                       COUNT(u.telegram_id) FILTER (WHERE u.phone IS NOT NULL),
                       COUNT(u.telegram_id) FILTER (WHERE u.promo_code IS NOT NULL)
                FROM referral_links AS r
                LEFT JOIN users AS u ON u.referral_source = r.slug
                GROUP BY r.slug, r.name, r.active, r.created_at
                ORDER BY r.created_at DESC, r.slug
                """
            )
            rows = await cursor.fetchall()
        return [
            ReferralLink(
                slug=str(row[0]),
                name=str(row[1]),
                active=bool(row[2]),
                created_at=str(row[3]),
                visitors=int(row[4]),
                phones=int(row[5]),
                registered=int(row[6]),
            )
            for row in rows
        ]

    async def set_referral_link_active(self, slug: str, active: bool) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                "UPDATE referral_links SET active = ? WHERE slug = ?",
                (int(active), slug),
            )
            await db.commit()
            return cursor.rowcount > 0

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
                await db.execute(
                    "DELETE FROM user_events WHERE telegram_id = ?",
                    (telegram_id,),
                )
                await db.commit()
                return promo_code
            except Exception:
                await db.rollback()
                raise

    async def admin_users(
        self, limit: int = 100, offset: int = 0
    ) -> list[AdminUser]:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT ABS(telegram_id), platform, username, referral_source, phone,
                       child_name, child_birth_date, promo_code, consent_at,
                       created_at
                FROM users
                ORDER BY created_at DESC, telegram_id DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            )
            rows = await cursor.fetchall()
        return [AdminUser(*row) for row in rows]

    async def admin_user_count(self) -> int:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute("SELECT COUNT(*) FROM users")
            row = await cursor.fetchone()
        return int(row[0]) if row else 0

    async def admin_user(
        self, user_id: int | str, platform: str | int = "telegram"
    ) -> AdminUser | None:
        # Accept the earlier (platform, user_id) call form during migration.
        if isinstance(user_id, str) and isinstance(platform, int):
            user_id, platform = platform, user_id
        if not isinstance(user_id, int) or not isinstance(platform, str):
            return None
        internal_id = self.storage_user_id(user_id, platform)
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT ABS(telegram_id), platform, username, referral_source, phone,
                       child_name, child_birth_date, promo_code, consent_at,
                       created_at
                FROM users WHERE telegram_id = ? AND platform = ?
                """,
                (internal_id, platform),
            )
            row = await cursor.fetchone()
        return AdminUser(*row) if row else None

    async def log_user_event(
        self,
        telegram_id: int,
        event_type: str,
        title: str,
        details: str | None = None,
        platform: str = "telegram",
    ) -> None:
        internal_id = self.storage_user_id(telegram_id, platform)
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO user_events(telegram_id, event_type, title, details)
                VALUES (?, ?, ?, ?)
                """,
                (internal_id, event_type, title, details),
            )
            await db.commit()

    async def user_events(
        self, telegram_id: int, limit: int = 500, platform: str = "telegram"
    ) -> list[UserEvent]:
        internal_id = self.storage_user_id(telegram_id, platform)
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT id, telegram_id, event_type, title, details, created_at
                FROM user_events
                WHERE telegram_id = ?
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (internal_id, limit),
            )
            rows = await cursor.fetchall()
        return [UserEvent(*row) for row in rows]

    async def dashboard_stats(self) -> dict[str, int]:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT COUNT(*),
                       COUNT(*) FILTER (WHERE phone IS NOT NULL),
                       COUNT(*) FILTER (WHERE promo_code IS NOT NULL),
                       COUNT(*) FILTER (WHERE consent_at IS NOT NULL)
                FROM users
                """
            )
            row = await cursor.fetchone()
        available, issued = await self.stats()
        return {
            "users": int(row[0]) if row else 0,
            "applications": int(row[1]) if row else 0,
            "registered": int(row[2]) if row else 0,
            "consented": int(row[3]) if row else 0,
            "promo_available": available,
            "promo_issued": issued,
        }

    async def create_broadcast(
        self,
        text: str,
        media_type: str | None,
        media_path: str | None,
        button_text: str | None,
        button_url: str | None,
        audience_source: str | None,
        audience_segment: str = "all",
    ) -> int:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                INSERT INTO broadcasts(
                    text, media_type, media_path, button_text, button_url,
                    audience_source, audience_segment
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    text,
                    media_type,
                    media_path,
                    button_text,
                    button_url,
                    audience_source,
                    audience_segment,
                ),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def broadcasts(self, limit: int = 30) -> list[Broadcast]:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT id, text, media_type, media_path, button_text,
                       button_url, audience_source, audience_segment,
                       status, total, sent,
                       failed, created_at
                FROM broadcasts ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()
        return [Broadcast(*row) for row in rows]

    async def claim_broadcast(self) -> Broadcast | None:
        async with aiosqlite.connect(self.path, isolation_level=None) as db:
            await db.execute("BEGIN IMMEDIATE")
            cursor = await db.execute(
                "SELECT id FROM broadcasts WHERE status = 'queued' ORDER BY id LIMIT 1"
            )
            row = await cursor.fetchone()
            if not row:
                await db.rollback()
                return None
            broadcast_id = int(row[0])
            await db.execute(
                """
                UPDATE broadcasts SET status = 'running',
                    started_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (broadcast_id,),
            )
            await db.commit()
        return await self.get_broadcast(broadcast_id)

    async def get_broadcast(self, broadcast_id: int) -> Broadcast | None:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT id, text, media_type, media_path, button_text,
                       button_url, audience_source, audience_segment,
                       status, total, sent,
                       failed, created_at
                FROM broadcasts WHERE id = ?
                """,
                (broadcast_id,),
            )
            row = await cursor.fetchone()
        return Broadcast(*row) if row else None

    async def recover_running_broadcasts(self) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE broadcasts SET status = 'queued' WHERE status = 'running'"
            )
            await db.commit()

    async def broadcast_recipients(
        self, source: str | None, segment: str = "all"
    ) -> list[int]:
        conditions: list[str] = []
        params: list[object] = []
        if source:
            conditions.append("referral_source = ?")
            params.append(source)
        segment_conditions = {
            "no_phone": "phone IS NULL",
            "no_child": (
                "phone IS NOT NULL AND "
                "(child_name IS NULL OR child_birth_date IS NULL)"
            ),
            "no_promo": "child_name IS NOT NULL AND promo_code IS NULL",
            "registered": "promo_code IS NOT NULL",
        }
        if segment in segment_conditions:
            conditions.append(segment_conditions[segment])
        conditions.append("platform = 'telegram'")
        query = "SELECT telegram_id FROM users"
        if conditions:
            query += " WHERE " + " AND ".join(f"({item})" for item in conditions)
        query += " ORDER BY telegram_id"
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(query, tuple(params))
            rows = await cursor.fetchall()
        return [int(row[0]) for row in rows]

    async def start_broadcast_deliveries(
        self, broadcast_id: int, recipients: list[int]
    ) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.executemany(
                """
                INSERT OR IGNORE INTO broadcast_deliveries(
                    broadcast_id, telegram_id, status
                ) VALUES (?, ?, 'pending')
                """,
                ((broadcast_id, telegram_id) for telegram_id in recipients),
            )
            await db.execute(
                "UPDATE broadcasts SET total = ? WHERE id = ?",
                (len(recipients), broadcast_id),
            )
            await db.commit()

    async def pending_deliveries(self, broadcast_id: int) -> list[int]:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT telegram_id FROM broadcast_deliveries
                WHERE broadcast_id = ? AND status = 'pending'
                """,
                (broadcast_id,),
            )
            rows = await cursor.fetchall()
        return [int(row[0]) for row in rows]

    async def mark_delivery(
        self, broadcast_id: int, telegram_id: int, error: str | None
    ) -> None:
        status = "failed" if error else "sent"
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                UPDATE broadcast_deliveries
                SET status = ?, error = ?, sent_at = CURRENT_TIMESTAMP
                WHERE broadcast_id = ? AND telegram_id = ?
                """,
                (status, error, broadcast_id, telegram_id),
            )
            counter = "failed" if error else "sent"
            await db.execute(
                f"UPDATE broadcasts SET {counter} = {counter} + 1 WHERE id = ?",
                (broadcast_id,),
            )
            await db.commit()

    async def complete_broadcast(self, broadcast_id: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                UPDATE broadcasts SET status = 'completed',
                    completed_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (broadcast_id,),
            )
            await db.commit()
