import asyncio
import logging

from aiogram import Bot, Dispatcher

from app.config import Settings
from app.database import Database
from app.handlers import create_router
from app.promocodes import load_codes


async def main() -> None:
    settings = Settings()  # type: ignore[call-arg]
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)

    db = Database(settings.database_path)
    await db.initialize()
    try:
        codes = load_codes(settings.promocodes_file)
        added, removed = await db.sync_available_codes(codes)
        logger.info(
            "Loaded %d promo codes from %s; added %d, removed %d",
            len(codes),
            settings.promocodes_file,
            added,
            removed,
        )
    except Exception:
        logger.exception(
            "Could not load promo codes file; continuing with locally cached codes"
        )

    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher()
    dispatcher.include_router(create_router(db, settings))
    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
