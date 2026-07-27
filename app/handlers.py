import asyncio
from contextlib import suppress

from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    CallbackQuery,
    FSInputFile,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

from app import texts
from app.config import Settings
from app.catalog import AgeCollection, COLLECTIONS, COLLECTIONS_BY_ID
from app.database import Database
from app.validators import normalize_phone, parse_child_data

REFERRAL_NAMES = {
    "katya": "Катя",
    "lena": "Лена",
    "liza": "Лиза",
    "undefined": "undefined",
}

AGE_OFFER_DELAY_SECONDS = 3 * 60


class RegistrationFlow(StatesGroup):
    phone = State()
    child = State()


def contact_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="📱 Отправить номер телефона",
                    request_contact=True,
                    style="success",
                )
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def buy_keyboard(
    url: str, include_age_offer: bool = False
) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text="Перейти к покупкам на Ozon",
                url=url,
                style="danger",
            )
        ]
    ]
    if include_age_offer:
        rows.append(
            [
                InlineKeyboardButton(
                    text="Получить подборку игрушек по возрастам",
                    callback_data="show_age_offer",
                    style="danger",
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def age_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=collection.button_text,
                    callback_data=f"age:{collection.callback_id}",
                    style="danger",
                )
            ]
            for collection in COLLECTIONS
        ]
    )


def products_keyboard(collection: AgeCollection) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"🧸 {product.title}",
                    url=product.url,
                    style="danger",
                )
            ]
            for product in collection.products
        ]
    )


def create_router(db: Database, settings: Settings) -> Router:
    router = Router()
    age_offer_tasks: dict[int, asyncio.Task[None]] = {}

    async def send_age_offer(message: Message) -> None:
        await message.answer(texts.AGE_OFFER, reply_markup=age_keyboard())

    def schedule_age_offer(message: Message, telegram_id: int) -> None:
        previous_task = age_offer_tasks.pop(telegram_id, None)
        if previous_task:
            previous_task.cancel()

        async def send_later() -> None:
            try:
                await asyncio.sleep(AGE_OFFER_DELAY_SECONDS)
                with suppress(TelegramBadRequest):
                    await message.edit_reply_markup(
                        reply_markup=buy_keyboard(settings.ozon_url)
                    )
                await send_age_offer(message)
                await db.log_user_event(
                    telegram_id,
                    "bot",
                    "Бот автоматически отправил подборку по возрастам",
                    "Предложение отправлено через 3 минуты после промокода",
                )
            except asyncio.CancelledError:
                return
            finally:
                current_task = asyncio.current_task()
                if age_offer_tasks.get(telegram_id) is current_task:
                    age_offer_tasks.pop(telegram_id, None)

        age_offer_tasks[telegram_id] = asyncio.create_task(send_later())

    async def send_promo_and_offer(message: Message, code: str) -> None:
        promo_message = await message.answer(
            texts.promo(code),
            parse_mode=ParseMode.HTML,
            reply_markup=buy_keyboard(
                settings.ozon_url, include_age_offer=True
            ),
        )
        if message.from_user:
            await db.log_user_event(
                message.from_user.id,
                "bot",
                "Бот отправил персональный промокод",
                f"Промокод: {code}",
            )
            schedule_age_offer(promo_message, message.from_user.id)

    @router.message(CommandStart())
    async def start(message: Message, state: FSMContext) -> None:
        if not message.from_user:
            return
        parts = (message.text or "").split(maxsplit=1)
        requested_source = parts[1].strip().lower() if len(parts) == 2 else None
        source = "undefined"
        if (
            requested_source
            and requested_source != "undefined"
            and await db.referral_link_is_active(requested_source)
        ):
            source = requested_source
        await db.save_referral(message.from_user.id, source)
        await db.log_user_event(
            message.from_user.id,
            "user",
            "Пользователь запустил бота",
            f"Источник: {source}",
        )
        registration = await db.get_registration(message.from_user.id)
        if registration:
            await state.clear()
            await db.log_user_event(
                message.from_user.id,
                "bot",
                "Бот распознал повторный вход",
            )
            await send_promo_and_offer(message, registration.promo_code)
            return
        await state.set_state(RegistrationFlow.phone)
        await message.answer(
            texts.start_with_legal_links(
                settings.privacy_policy_url,
                settings.personal_data_policy_url,
                settings.marketing_consent_url,
            ),
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        await message.answer(
            "Отправьте номер сообщением или нажмите кнопку ниже.",
            reply_markup=contact_keyboard(),
        )
        await db.log_user_event(
            message.from_user.id,
            "bot",
            "Бот запросил номер телефона",
        )

    @router.message(RegistrationFlow.phone, F.contact)
    async def accept_contact(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.contact:
            return
        if (
            message.contact.user_id is not None
            and message.contact.user_id != message.from_user.id
        ):
            await db.log_user_event(
                message.from_user.id,
                "validation_error",
                "Отклонён чужой контакт",
            )
            await message.answer(texts.INVALID_PHONE)
            return
        phone = normalize_phone(message.contact.phone_number)
        if not phone:
            await db.log_user_event(
                message.from_user.id,
                "validation_error",
                "Введён некорректный номер телефона",
            )
            await message.answer(texts.INVALID_PHONE)
            return
        await db.save_phone(
            message.from_user.id, message.from_user.username, phone
        )
        await db.log_user_event(
            message.from_user.id,
            "user",
            "Пользователь отправил контакт",
            f"Телефон: {phone}",
        )
        await state.set_state(RegistrationFlow.child)
        await message.answer(texts.ASK_CHILD, reply_markup=ReplyKeyboardRemove())
        await db.log_user_event(
            message.from_user.id, "bot", "Бот запросил данные ребёнка"
        )

    @router.message(RegistrationFlow.phone, F.text)
    async def accept_phone(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            return
        phone = normalize_phone(message.text)
        if not phone:
            await db.log_user_event(
                message.from_user.id,
                "validation_error",
                "Введён некорректный номер телефона",
            )
            await message.answer(texts.INVALID_PHONE)
            return
        await db.save_phone(
            message.from_user.id, message.from_user.username, phone
        )
        await db.log_user_event(
            message.from_user.id,
            "user",
            "Пользователь ввёл номер телефона",
            f"Телефон: {phone}",
        )
        await state.set_state(RegistrationFlow.child)
        await message.answer(texts.ASK_CHILD, reply_markup=ReplyKeyboardRemove())
        await db.log_user_event(
            message.from_user.id, "bot", "Бот запросил данные ребёнка"
        )

    @router.message(RegistrationFlow.child, F.text)
    async def accept_child(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            return
        child = parse_child_data(message.text)
        if not child:
            await db.log_user_event(
                message.from_user.id,
                "validation_error",
                "Данные ребёнка не прошли проверку",
            )
            await message.answer(texts.INVALID_CHILD)
            return
        code = await db.register_child_and_assign_code(
            message.from_user.id, child.name, child.birth_date
        )
        if not code:
            await db.log_user_event(
                message.from_user.id,
                "bot_error",
                "Промокод не выдан",
                "Свободные промокоды закончились",
            )
            await message.answer(texts.NO_CODES)
            return
        await db.log_user_event(
            message.from_user.id,
            "user",
            "Пользователь зарегистрировал ребёнка",
            f"Имя: {child.name}; дата рождения: {child.birth_date:%d.%m.%Y}",
        )
        await state.clear()
        await send_promo_and_offer(message, code)

    @router.callback_query(F.data == "show_age_offer")
    async def show_age_offer(callback: CallbackQuery) -> None:
        task = age_offer_tasks.pop(callback.from_user.id, None)
        if task:
            task.cancel()
        await callback.answer()
        await db.log_user_event(
            callback.from_user.id,
            "user",
            "Пользователь запросил подборку по возрастам",
        )
        if callback.message:
            with suppress(TelegramBadRequest):
                await callback.message.edit_reply_markup(
                    reply_markup=buy_keyboard(settings.ozon_url)
                )
            await send_age_offer(callback.message)

    @router.callback_query(F.data.startswith("age:"))
    async def show_age_collection(callback: CallbackQuery) -> None:
        if not callback.from_user or not callback.data or not callback.message:
            await callback.answer()
            return
        collection_id = callback.data.removeprefix("age:")
        collection = COLLECTIONS_BY_ID.get(collection_id)
        if not collection:
            await callback.answer("Подборка не найдена", show_alert=True)
            return
        registration = await db.get_registration(callback.from_user.id)
        if not registration:
            await callback.answer(
                "Сначала получите промокод через /start", show_alert=True
            )
            return
        await callback.answer()
        await db.log_user_event(
            callback.from_user.id,
            "user",
            "Пользователь выбрал возрастную подборку",
            collection.title,
        )
        await callback.message.answer_photo(
            photo=FSInputFile(collection.image_path),
            caption=f"<b>{collection.title}</b>\n\n{collection.description}",
            parse_mode=ParseMode.HTML,
            reply_markup=products_keyboard(collection),
        )
        await callback.message.answer(
            texts.final_promo(registration.promo_code),
            parse_mode=ParseMode.HTML,
            reply_markup=buy_keyboard(settings.ozon_url),
        )
        await db.log_user_event(
            callback.from_user.id,
            "bot",
            "Бот отправил подборку игрушек",
            collection.title,
        )

    @router.message(Command("stats"))
    async def stats(message: Message) -> None:
        if not message.from_user or message.from_user.id not in settings.admin_telegram_ids:
            return
        available, issued = await db.stats()
        referrals = await db.referral_stats()
        referral_lines = "\n".join(
            f"{REFERRAL_NAMES.get(source, source)}: {count}"
            for source, count in referrals.items()
        )
        await message.answer(
            f"Промокоды:\nДоступно: {available}\nВыдано: {issued}"
            f"\n\nИсточники первого входа:\n{referral_lines}"
        )

    @router.message(RegistrationFlow.child)
    async def invalid_child(message: Message) -> None:
        if message.from_user:
            await db.log_user_event(
                message.from_user.id,
                "validation_error",
                "Получен неподдерживаемый ответ с данными ребёнка",
            )
        await message.answer(texts.INVALID_CHILD)

    @router.message(RegistrationFlow.phone)
    async def invalid_phone(message: Message) -> None:
        if message.from_user:
            await db.log_user_event(
                message.from_user.id,
                "validation_error",
                "Получен неподдерживаемый ответ вместо телефона",
            )
        await message.answer(texts.INVALID_PHONE)

    return router
