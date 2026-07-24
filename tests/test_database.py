from datetime import date

from app.database import Database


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
