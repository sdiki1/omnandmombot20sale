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
