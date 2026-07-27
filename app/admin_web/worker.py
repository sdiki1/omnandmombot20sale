import asyncio
import logging
from pathlib import Path

from aiogram import Bot
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup

from app.database import Broadcast, Database

logger = logging.getLogger(__name__)


class BroadcastWorker:
    def __init__(self, db: Database, bot: Bot) -> None:
        self.db = db
        self.bot = bot
        self._stopping = False

    async def run(self) -> None:
        while not self._stopping:
            broadcast = await self.db.claim_broadcast()
            if not broadcast:
                await asyncio.sleep(2)
                continue
            try:
                await self._deliver(broadcast)
            except Exception:
                logger.exception("Broadcast %s failed unexpectedly", broadcast.id)

    def stop(self) -> None:
        self._stopping = True

    async def _deliver(self, broadcast: Broadcast) -> None:
        recipients = await self.db.broadcast_recipients(
            broadcast.audience_source, broadcast.audience_segment
        )
        await self.db.start_broadcast_deliveries(broadcast.id, recipients)
        pending = await self.db.pending_deliveries(broadcast.id)
        for telegram_id in pending:
            error: str | None = None
            try:
                await self._send(telegram_id, broadcast)
                await asyncio.sleep(0.04)
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"[:500]
            await self.db.mark_delivery(broadcast.id, telegram_id, error)
            await self.db.log_user_event(
                telegram_id,
                "broadcast_error" if error else "broadcast",
                "Ошибка доставки рассылки" if error else "Бот отправил рассылку",
                error or f"Рассылка №{broadcast.id}",
            )
        await self.db.complete_broadcast(broadcast.id)

    async def _send(self, telegram_id: int, broadcast: Broadcast) -> None:
        keyboard = None
        if broadcast.button_text and broadcast.button_url:
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=broadcast.button_text,
                            url=broadcast.button_url,
                            style="danger",
                        )
                    ]
                ]
            )
        text = broadcast.text.strip()
        if not broadcast.media_type or not broadcast.media_path:
            await self.bot.send_message(
                telegram_id, text, reply_markup=keyboard
            )
            return

        media = FSInputFile(Path(broadcast.media_path))
        caption = text if len(text) <= 1024 else None
        media_keyboard = keyboard if caption is not None else None
        if broadcast.media_type == "photo":
            await self.bot.send_photo(
                telegram_id,
                media,
                caption=caption,
                reply_markup=media_keyboard,
            )
        elif broadcast.media_type == "video":
            await self.bot.send_video(
                telegram_id,
                media,
                caption=caption,
                reply_markup=media_keyboard,
            )
        else:
            await self.bot.send_document(
                telegram_id,
                media,
                caption=caption,
                reply_markup=media_keyboard,
            )
        if caption is None and text:
            await self.bot.send_message(
                telegram_id, text, reply_markup=keyboard
            )
