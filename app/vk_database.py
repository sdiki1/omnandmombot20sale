from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.database import Database


@dataclass(frozen=True)
class VKUser:
    vk_id: int
    referral_source: str
    phone: str | None
    child_name: str | None
    child_birth_date: str | None
    promo_code: str | None


class VKDatabase:
    """Compatibility adapter over the shared users table."""

    def __init__(self, path: Path) -> None:
        self.db = Database(path)

    async def initialize(self) -> None:
        await self.db.initialize()

    async def save_referral(self, vk_id: int, source: str) -> None:
        await self.db.save_referral(vk_id, source, platform="vk")

    async def get_user(self, vk_id: int) -> VKUser | None:
        user = await self.db.admin_user(vk_id, "vk")
        if user is None:
            return None
        return VKUser(
            vk_id=user.telegram_id,
            referral_source=user.referral_source or "undefined",
            phone=user.phone,
            child_name=user.child_name,
            child_birth_date=user.child_birth_date,
            promo_code=user.promo_code,
        )

    async def save_phone(self, vk_id: int, phone: str) -> None:
        await self.db.save_phone(vk_id, None, phone, platform="vk")

    async def log_event(
        self, vk_id: int, event_type: str, title: str, details: str | None = None
    ) -> None:
        await self.db.log_user_event(
            vk_id, event_type, title, details, platform="vk"
        )

    async def register_child_and_assign_code(
        self, vk_id: int, child_name: str, birth_date: date
    ) -> str | None:
        return await self.db.register_child_and_assign_code(
            vk_id, child_name, birth_date, platform="vk"
        )
