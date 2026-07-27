import sqlite3
from datetime import date

import aiosqlite

from app.database import Database
from app.vk_database import VKDatabase


async def test_assigns_each_code_once(tmp_path) -> None:
    db = Database(tmp_path / "bot.sqlite3")
    await db.initialize()
    await db.import_codes({"CODE1", "CODE2"})
    await db.save_phone(1, "first", "+79990000001")
    await db.save_phone(2, "second", "+79990000002")

    first = await db.register_child_and_assign_code(1, "Анна", date(2024, 1, 1))
    first_again = await db.register_child_and_assign_code(
        1, "Анна", date(2024, 1, 1)
    )
    second = await db.register_child_and_assign_code(
        2, "Мария", date(2023, 1, 1)
    )

    assert first == first_again
    assert first != second
    assert {first, second} == {"CODE1", "CODE2"}


async def test_sync_replaces_only_unassigned_codes(tmp_path) -> None:
    db = Database(tmp_path / "bot.sqlite3")
    await db.initialize()
    await db.import_codes({"ISSUED1", "OLD123"})
    await db.save_phone(1, "first", "+79990000001")
    issued = await db.register_child_and_assign_code(
        1, "Анна", date(2024, 1, 1)
    )

    added, removed = await db.sync_available_codes({"NEW123"})

    assert issued == "ISSUED1"
    assert (added, removed) == (1, 1)
    assert await db.get_registration(1) is not None
    assert await db.stats() == (1, 1)


async def test_referral_uses_first_touch_attribution(tmp_path) -> None:
    db = Database(tmp_path / "bot.sqlite3")
    await db.initialize()

    await db.save_referral(1, "katya")
    await db.save_referral(1, "lena")
    await db.save_referral(2, "liza")
    await db.save_phone(1, "first", "+79990000001")

    assert await db.referral_stats() == {"katya": 1, "liza": 1}


async def test_plain_start_category_can_be_undefined(tmp_path) -> None:
    db = Database(tmp_path / "bot.sqlite3")
    await db.initialize()

    await db.save_referral(1, "undefined")

    assert await db.referral_stats() == {"undefined": 1}


async def test_reset_user_releases_promo_code(tmp_path) -> None:
    db = Database(tmp_path / "bot.sqlite3")
    await db.initialize()
    await db.import_codes({"CODE123"})
    await db.save_phone(1, "first", "+79990000001")
    await db.register_child_and_assign_code(1, "Анна", date(2024, 1, 1))

    released = await db.reset_user(1)

    assert released == "CODE123"
    assert await db.get_registration(1) is None
    assert await db.stats() == (1, 0)
    assert await db.reset_user(1) is None


async def test_broadcast_queue_and_delivery_stats(tmp_path) -> None:
    db = Database(tmp_path / "bot.sqlite3")
    await db.initialize()
    await db.save_referral(1, "katya")
    await db.save_phone(1, "first", "+79990000001")
    await db.save_referral(2, "lena")
    await db.save_phone(2, "second", "+79990000002")
    broadcast_id = await db.create_broadcast(
        "Новость", None, None, None, None, "katya"
    )

    broadcast = await db.claim_broadcast()
    assert broadcast is not None
    assert broadcast.id == broadcast_id
    recipients = await db.broadcast_recipients(broadcast.audience_source)
    assert recipients == [1]
    await db.start_broadcast_deliveries(broadcast.id, recipients)
    await db.mark_delivery(broadcast.id, 1, None)
    await db.complete_broadcast(broadcast.id)

    completed = await db.get_broadcast(broadcast.id)
    assert completed is not None
    assert completed.status == "completed"
    assert (completed.total, completed.sent, completed.failed) == (1, 1, 0)


async def test_user_action_history(tmp_path) -> None:
    db = Database(tmp_path / "bot.sqlite3")
    await db.initialize()
    await db.save_referral(1, "katya")

    await db.log_user_event(1, "user", "Пользователь запустил бота", "Катя")
    await db.log_user_event(1, "bot", "Бот запросил телефон")

    user = await db.admin_user(1, "telegram")
    events = await db.user_events(1)
    assert user is not None
    assert user.telegram_id == 1
    assert [event.event_type for event in events] == ["bot", "user"]
    assert events[0].title == "Бот запросил телефон"


async def test_vk_and_telegram_share_database_and_promo_pool(tmp_path) -> None:
    path = tmp_path / "bot.sqlite3"
    db = Database(path)
    vk_db = VKDatabase(path)
    await db.initialize()
    await vk_db.initialize()
    await db.import_codes({"CODE1", "CODE2"})

    await db.save_referral(123, "katya")
    await db.save_phone(123, "telegram_user", "+79990000001")
    telegram_code = await db.register_child_and_assign_code(
        123, "Анна", date(2024, 1, 1)
    )
    await vk_db.save_referral(123, "lena")
    await vk_db.save_phone(123, "+79990000002")
    vk_code = await vk_db.register_child_and_assign_code(
        123, "Ольга", date(2023, 1, 1)
    )

    assert telegram_code != vk_code
    assert {telegram_code, vk_code} == {"CODE1", "CODE2"}
    users = await db.admin_users()
    assert {(user.platform, user.telegram_id) for user in users} == {
        ("telegram", 123),
        ("vk", 123),
    }


async def test_broadcast_recipient_segments(tmp_path) -> None:
    db = Database(tmp_path / "bot.sqlite3")
    await db.initialize()
    await db.import_codes({"CODE123"})
    await db.save_referral(1, "katya")
    await db.save_referral(2, "katya")
    await db.save_phone(2, "second", "+79990000002")
    await db.save_referral(3, "lena")
    await db.save_phone(3, "third", "+79990000003")
    await db.register_child_and_assign_code(3, "Анна", date(2024, 1, 1))
    await db.save_referral(4, "lena")
    await db.save_phone(4, "fourth", "+79990000004")
    await db.register_child_and_assign_code(4, "Ольга", date(2023, 1, 1))

    assert await db.broadcast_recipients(None, "all") == [1, 2, 3, 4]
    assert await db.broadcast_recipients(None, "no_phone") == [1]
    assert await db.broadcast_recipients(None, "no_child") == [2]
    assert await db.broadcast_recipients(None, "no_promo") == [4]
    assert await db.broadcast_recipients(None, "registered") == [3]
    assert await db.broadcast_recipients("katya", "no_phone") == [1]
    assert await db.broadcast_recipients("lena", "no_phone") == []


async def test_telegram_and_vk_share_one_users_table(tmp_path) -> None:
    path = tmp_path / "bot.sqlite3"
    db = Database(path)
    await db.initialize()
    vk_db = VKDatabase(path)
    await vk_db.initialize()

    await db.save_referral(42, "katya")
    await vk_db.save_referral(42, "lena")
    await vk_db.save_phone(42, "+79990000042")

    users = await db.admin_users()
    assert {(user.platform, user.telegram_id) for user in users} == {
        ("telegram", 42),
        ("vk", 42),
    }
    assert await db.admin_user(42, "vk") is not None
    assert (await vk_db.get_user(42)).phone == "+79990000042"  # type: ignore[union-attr]


async def test_legacy_vk_users_are_migrated_to_shared_table(tmp_path) -> None:
    path = tmp_path / "bot.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute(
            """
            CREATE TABLE vk_users (
                vk_id INTEGER PRIMARY KEY,
                referral_source TEXT,
                phone TEXT,
                child_name TEXT,
                child_birth_date TEXT,
                promo_code TEXT,
                consent_at TEXT,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        connection.execute(
            """
            INSERT INTO vk_users VALUES (
                77, 'lena', '+79990000077', 'Лиза', '2024-01-01',
                'VKCODE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        )

    db = Database(path)
    await db.initialize()

    user = await db.admin_user(77, "vk")
    assert user is not None
    assert user.phone == "+79990000077"
    with sqlite3.connect(path) as connection:
        legacy_table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'vk_users'"
        ).fetchone()
    assert legacy_table is None


async def test_legacy_vk_users_are_migrated_to_shared_users(tmp_path) -> None:
    path = tmp_path / "bot.sqlite3"
    async with aiosqlite.connect(path) as raw_db:
        await raw_db.execute(
            """
            CREATE TABLE vk_users (
                vk_id INTEGER PRIMARY KEY, referral_source TEXT, phone TEXT,
                child_name TEXT, child_birth_date TEXT, promo_code TEXT,
                consent_at TEXT, created_at TEXT, updated_at TEXT
            )
            """
        )
        await raw_db.execute(
            """
            INSERT INTO vk_users VALUES (
                77, 'liza', '+79990000077', 'Лиза', '2024-01-01', NULL,
                CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        )
        await raw_db.commit()

    db = Database(path)
    await db.initialize()

    migrated = await db.admin_user(77, "vk")
    assert migrated is not None
    assert migrated.phone == "+79990000077"
    async with aiosqlite.connect(path) as raw_db:
        cursor = await raw_db.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'vk_users'"
        )
        assert await cursor.fetchone() is None


async def test_legacy_vk_users_are_migrated_to_shared_table(tmp_path) -> None:
    path = tmp_path / "bot.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE vk_users (
                vk_id INTEGER PRIMARY KEY,
                referral_source TEXT NOT NULL DEFAULT 'undefined',
                phone TEXT,
                child_name TEXT,
                child_birth_date TEXT,
                promo_code TEXT UNIQUE,
                consent_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            INSERT INTO vk_users(vk_id, referral_source, phone)
            VALUES (77, 'liza', '+79990000077');
            """
        )

    db = Database(path)
    await db.initialize()

    user = await db.admin_user("vk", 77)
    assert user is not None
    assert (user.platform, user.telegram_id, user.phone) == (
        "vk", 77, "+79990000077"
    )
    with sqlite3.connect(path) as connection:
        table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'vk_users'"
        ).fetchone()
    assert table is None


async def test_migrates_legacy_vk_users_into_shared_table(tmp_path) -> None:
    path = tmp_path / "bot.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute(
        """
        CREATE TABLE vk_users (
            vk_id INTEGER PRIMARY KEY, referral_source TEXT, phone TEXT,
            child_name TEXT, child_birth_date TEXT, promo_code TEXT,
            consent_at TEXT, created_at TEXT, updated_at TEXT
        )
        """
    )
    connection.execute(
        """
        INSERT INTO vk_users VALUES (
            77, 'lena', '+79990000077', 'Лена', '2020-01-02', 'VKCODE',
            CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    connection.commit()
    connection.close()

    db = Database(path)
    await db.initialize()

    migrated = await db.admin_user("vk", 77)
    assert migrated is not None
    assert (migrated.platform, migrated.phone, migrated.promo_code) == (
        "vk", "+79990000077", "VKCODE"
    )
    connection = sqlite3.connect(path)
    assert connection.execute(
        "SELECT 1 FROM sqlite_master WHERE name = 'vk_users'"
    ).fetchone() is None
    connection.close()


async def test_dynamic_referral_links_and_conversion_stats(tmp_path) -> None:
    db = Database(tmp_path / "bot.sqlite3")
    await db.initialize()
    await db.create_referral_link("blog_july", "Блогеры — июль")
    assert await db.referral_link_is_active("blog_july") is True

    await db.save_referral(1, "blog_july")
    await db.save_referral(1, "lena")
    await db.save_referral(2, "blog_july")
    await db.save_phone(2, "second", "+79990000002")

    links = {link.slug: link for link in await db.referral_links()}
    campaign = links["blog_july"]
    assert (campaign.visitors, campaign.phones, campaign.registered) == (2, 1, 0)
    assert await db.referral_stats() == {"blog_july": 2}

    assert await db.set_referral_link_active("blog_july", False) is True
    assert await db.referral_link_is_active("blog_july") is False
