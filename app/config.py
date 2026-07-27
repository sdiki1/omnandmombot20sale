from pathlib import Path
from typing import Annotated

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    bot_token: str
    bot_username: str | None = None
    vk_bot_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices("VK_BOT_TOKEN", "VK_GROUP_TOKEN"),
    )
    vk_group_id: int | None = None
    vk_api_version: str = "5.199"
    ozon_url: str
    database_path: Path = Path("data/bot.sqlite3")
    promocodes_file: Path = Path("promo.txt")
    privacy_policy_url: str | None = None
    personal_data_policy_url: str | None = None
    marketing_consent_url: str | None = None
    admin_telegram_ids: Annotated[frozenset[int], NoDecode] = Field(
        default_factory=frozenset
    )
    admin_username: str | None = None
    admin_password: str | None = None
    admin_media_path: Path = Path("data/admin-media")
    admin_port: int = 8080
    log_level: str = "INFO"

    @field_validator("admin_telegram_ids", mode="before")
    @classmethod
    def parse_admin_ids(cls, value: object) -> object:
        if isinstance(value, str):
            return frozenset(
                int(item.strip()) for item in value.split(",") if item.strip()
            )
        return value
