import argparse
import asyncio

from app.config import Settings
from app.database import Database


async def reset_user(telegram_id: int) -> None:
    settings = Settings()  # type: ignore[call-arg]
    db = Database(settings.database_path)
    await db.initialize()
    promo_code = await db.reset_user(telegram_id)
    if promo_code is None:
        print(f"Пользователь {telegram_id} не найден.")
        return
    print(
        f"Пользователь {telegram_id} удалён. "
        f"Промокод {promo_code} возвращён в пул."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="OM&MOM bot administration")
    subparsers = parser.add_subparsers(dest="command", required=True)
    reset_parser = subparsers.add_parser("reset-user")
    reset_parser.add_argument("telegram_id", type=int)
    args = parser.parse_args()

    if args.command == "reset-user":
        asyncio.run(reset_user(args.telegram_id))


if __name__ == "__main__":
    main()
