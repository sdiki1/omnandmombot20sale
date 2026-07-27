from __future__ import annotations

import asyncio
import json
import logging
import secrets
from contextlib import suppress
from html import unescape
from pathlib import Path
from re import sub
from typing import Any

import aiohttp

from app import texts
from app.catalog import COLLECTIONS, COLLECTIONS_BY_ID, AgeCollection
from app.config import Settings
from app.database import Database
from app.promocodes import load_codes
from app.validators import normalize_phone, parse_child_data
from app.vk_database import VKDatabase

AGE_OFFER_DELAY_SECONDS = 3 * 60
logger = logging.getLogger(__name__)


def plain(value: str) -> str:
    return unescape(sub(r"<[^>]+>", "", value))


def text_button(label: str, payload: dict[str, str]) -> dict[str, Any]:
    return {
        "action": {
            "type": "text",
            "label": label,
            "payload": json.dumps(payload, ensure_ascii=False),
        },
        "color": "negative",
    }


def link_button(label: str, url: str) -> dict[str, Any]:
    return {"action": {"type": "open_link", "label": label, "link": url}}


def keyboard(rows: list[list[dict[str, Any]]]) -> str:
    return json.dumps({"inline": True, "buttons": rows}, ensure_ascii=False)


class VKBot:
    def __init__(self, settings: Settings, db: VKDatabase) -> None:
        if not settings.vk_bot_token or not settings.vk_group_id:
            raise RuntimeError("VK_BOT_TOKEN and VK_GROUP_ID must be configured")
        self.settings = settings
        self.db = db
        self.token = settings.vk_bot_token
        self.group_id = settings.vk_group_id
        self.session = aiohttp.ClientSession()
        self.age_tasks: dict[int, asyncio.Task[None]] = {}

    async def api(self, method: str, **params: object) -> Any:
        payload = {
            "access_token": self.token,
            "v": self.settings.vk_api_version,
            **params,
        }
        async with self.session.post(
            f"https://api.vk.com/method/{method}", data=payload
        ) as response:
            result = await response.json()
        if "error" in result:
            raise RuntimeError(f"VK API {method}: {result['error']}")
        return result["response"]

    async def send(
        self,
        user_id: int,
        message: str,
        *,
        keyboard_value: str | None = None,
        attachment: str | None = None,
    ) -> None:
        params: dict[str, object] = {
            "user_id": user_id,
            "random_id": secrets.randbelow(2_147_483_647),
            "message": message,
        }
        if keyboard_value:
            params["keyboard"] = keyboard_value
        if attachment:
            params["attachment"] = attachment
        await self.api("messages.send", **params)

    async def upload_photo(self, user_id: int, path: str) -> str:
        server = await self.api("photos.getMessagesUploadServer", peer_id=user_id)
        form = aiohttp.FormData()
        form.add_field(
            "photo",
            Path(path).read_bytes(),
            filename=Path(path).name,
            content_type="image/png",
        )
        async with self.session.post(server["upload_url"], data=form) as response:
            uploaded = await response.json()
        saved = await self.api(
            "photos.saveMessagesPhoto",
            photo=uploaded["photo"],
            server=uploaded["server"],
            hash=uploaded["hash"],
        )
        photo = saved[0]
        return f"photo{photo['owner_id']}_{photo['id']}"

    def buy_keyboard(self, include_age_offer: bool = False) -> str:
        rows = [[link_button("Перейти к покупкам на Ozon", self.settings.ozon_url)]]
        if include_age_offer:
            rows.append(
                [
                    text_button(
                        "Получить подборку игрушек по возрастам",
                        {"action": "age_offer"},
                    )
                ]
            )
        return keyboard(rows)

    async def send_start(self, user_id: int) -> None:
        legal = (
            f"{texts.START}\n\nОтправляя данные, вы соглашаетесь с документами:\n"
            f"Политика конфиденциальности: {self.settings.privacy_policy_url or '—'}\n"
            "Согласие на обработку персональных данных: "
            f"{self.settings.personal_data_policy_url or '—'}\n"
            "Согласие на получение сообщений от OM&MOM: "
            f"{self.settings.marketing_consent_url or '—'}"
        )
        await self.send(user_id, legal)

    async def send_promo(self, user_id: int, code: str) -> None:
        await self.send(
            user_id,
            plain(texts.promo(code)),
            keyboard_value=self.buy_keyboard(include_age_offer=True),
        )
        old_task = self.age_tasks.pop(user_id, None)
        if old_task:
            old_task.cancel()

        async def later() -> None:
            try:
                await asyncio.sleep(AGE_OFFER_DELAY_SECONDS)
                await self.send_age_offer(user_id)
            except asyncio.CancelledError:
                pass
            finally:
                if self.age_tasks.get(user_id) is asyncio.current_task():
                    self.age_tasks.pop(user_id, None)

        self.age_tasks[user_id] = asyncio.create_task(later())

    async def send_age_offer(self, user_id: int) -> None:
        rows = [
            [text_button(item.button_text, {"action": "age", "id": item.callback_id})]
            for item in COLLECTIONS
        ]
        await self.send(user_id, texts.AGE_OFFER, keyboard_value=keyboard(rows))

    async def send_collection(
        self, user_id: int, collection: AgeCollection, code: str
    ) -> None:
        attachment: str | None = None
        try:
            attachment = await self.upload_photo(user_id, collection.image_path)
        except Exception:
            logger.exception("Could not upload VK catalog image %s", collection.image_path)
        product_rows = [
            [link_button(f"🧸 {product.title}", product.url)]
            for product in collection.products
        ]
        chunks = [product_rows[index : index + 10] for index in range(0, len(product_rows), 10)]
        await self.send(
            user_id,
            f"{collection.title}\n\n{collection.description}",
            keyboard_value=keyboard(chunks[0]),
            attachment=attachment,
        )
        for extra_rows in chunks[1:]:
            await self.send(user_id, "Ещё игрушки:", keyboard_value=keyboard(extra_rows))
        await self.send(
            user_id,
            plain(texts.final_promo(code)),
            keyboard_value=self.buy_keyboard(),
        )

    async def handle_message(self, event: dict[str, Any]) -> None:
        message = event["object"]["message"]
        user_id = int(message["from_id"])
        raw_text = str(message.get("text", "")).strip()
        try:
            payload = json.loads(message.get("payload") or "{}")
        except (TypeError, json.JSONDecodeError):
            payload = {}

        user = await self.db.get_user(user_id)
        if user is None:
            source = str(payload.get("source", "undefined")).lower()
            parts = raw_text.lower().split()
            if len(parts) > 1 and parts[0] in {"/start", "start", "начать"}:
                source = parts[1]
            if source not in {"katya", "lena", "liza"}:
                source = "undefined"
            await self.db.save_referral(user_id, source)
            await self.db.log_event(
                user_id, "user", "Пользователь запустил VK-бота", f"Источник: {source}"
            )
            await self.send_start(user_id)
            return

        action = payload.get("action")
        if action == "age_offer":
            task = self.age_tasks.pop(user_id, None)
            if task:
                task.cancel()
            await self.db.log_event(
                user_id, "user", "Пользователь запросил подборку по возрастам"
            )
            await self.send_age_offer(user_id)
            return
        if action == "age":
            collection = COLLECTIONS_BY_ID.get(str(payload.get("id", "")))
            if collection and user.promo_code:
                await self.db.log_event(
                    user_id, "user", "Пользователь выбрал возрастную подборку", collection.title
                )
                await self.send_collection(user_id, collection, user.promo_code)
            return
        if user.promo_code:
            await self.send_promo(user_id, user.promo_code)
            return
        if not user.phone:
            phone = normalize_phone(raw_text)
            if not phone:
                await self.send(user_id, texts.INVALID_PHONE)
                return
            await self.db.save_phone(user_id, phone)
            await self.db.log_event(
                user_id, "user", "Пользователь ввёл номер телефона", f"Телефон: {phone}"
            )
            await self.send(user_id, texts.ASK_CHILD)
            return
        child = parse_child_data(raw_text)
        if not child:
            await self.send(user_id, texts.INVALID_CHILD)
            return
        code = await self.db.register_child_and_assign_code(
            user_id, child.name, child.birth_date
        )
        if not code:
            await self.send(user_id, texts.NO_CODES)
            return
        await self.db.log_event(
            user_id,
            "user",
            "Пользователь зарегистрировал ребёнка",
            f"Имя: {child.name}; дата рождения: {child.birth_date:%d.%m.%Y}",
        )
        await self.db.log_event(
            user_id, "bot", "VK-бот отправил персональный промокод", f"Промокод: {code}"
        )
        await self.send_promo(user_id, code)

    async def run(self) -> None:
        long_poll = await self.api("groups.getLongPollServer", group_id=self.group_id)
        server, key, ts = long_poll["server"], long_poll["key"], long_poll["ts"]
        try:
            while True:
                try:
                    async with self.session.get(
                        server,
                        params={"act": "a_check", "key": key, "ts": ts, "wait": 25},
                        timeout=aiohttp.ClientTimeout(total=35),
                    ) as response:
                        data = await response.json()
                    if "failed" in data:
                        long_poll = await self.api(
                            "groups.getLongPollServer", group_id=self.group_id
                        )
                        server, key, ts = (
                            long_poll["server"], long_poll["key"], long_poll["ts"]
                        )
                        continue
                    ts = data["ts"]
                    for event in data.get("updates", []):
                        if event.get("type") == "message_new":
                            try:
                                await self.handle_message(event)
                            except Exception:
                                logger.exception("VK message handling failed")
                except (aiohttp.ClientError, asyncio.TimeoutError):
                    logger.exception("VK long poll connection failed; retrying")
                    await asyncio.sleep(3)
        finally:
            for task in self.age_tasks.values():
                task.cancel()
            await self.session.close()


async def main() -> None:
    settings = Settings()  # type: ignore[call-arg]
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    database = Database(settings.database_path)
    await database.initialize()
    try:
        await database.sync_available_codes(load_codes(settings.promocodes_file))
    except Exception:
        logger.exception("Could not synchronize promo codes for VK")
    vk_db = VKDatabase(settings.database_path)
    await vk_db.initialize()
    bot = VKBot(settings, vk_db)
    await bot.run()


if __name__ == "__main__":
    with suppress(KeyboardInterrupt):
        asyncio.run(main())
