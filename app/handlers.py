from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    CallbackQuery,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

from app import texts
from app.config import Settings
from app.catalog import AgeCollection, COLLECTIONS, COLLECTIONS_BY_ID
from app.database import Database
from app.validators import normalize_phone, parse_child_data


class RegistrationFlow(StatesGroup):
    phone = State()
    child = State()


def contact_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Отправить номер телефона", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def buy_keyboard(url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Перейти к покупкам на Ozon", url=url)]
        ]
    )


def age_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=collection.button_text,
                    callback_data=f"age:{collection.callback_id}",
                )
            ]
            for collection in COLLECTIONS
        ]
    )


def products_keyboard(collection: AgeCollection) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"Смотреть игрушку {number}", url=url)]
            for number, url in enumerate(collection.product_urls, start=1)
        ]
    )


def legal_keyboard(settings: Settings) -> InlineKeyboardMarkup | None:
    buttons: list[InlineKeyboardButton] = []
    if settings.privacy_policy_url:
        buttons.append(
            InlineKeyboardButton(
                text="Политика конфиденциальности",
                url=settings.privacy_policy_url,
            )
        )
    if settings.personal_data_policy_url:
        buttons.append(
            InlineKeyboardButton(
                text="Обработка персональных данных",
                url=settings.personal_data_policy_url,
            )
        )
    return InlineKeyboardMarkup(inline_keyboard=[[item] for item in buttons]) if buttons else None


def create_router(db: Database, settings: Settings) -> Router:
    router = Router()

    async def send_promo_and_offer(message: Message, code: str) -> None:
        await message.answer(
            texts.promo(code),
            parse_mode=ParseMode.HTML,
            reply_markup=buy_keyboard(settings.ozon_url),
        )
        await message.answer(texts.AGE_OFFER, reply_markup=age_keyboard())

    @router.message(CommandStart())
    async def start(message: Message, state: FSMContext) -> None:
        if not message.from_user:
            return
        registration = await db.get_registration(message.from_user.id)
        if registration:
            await state.clear()
            await send_promo_and_offer(message, registration.promo_code)
            return
        await state.set_state(RegistrationFlow.phone)
        await message.answer(
            texts.START,
            reply_markup=legal_keyboard(settings),
        )
        await message.answer(
            "Отправьте номер сообщением или нажмите кнопку ниже.",
            reply_markup=contact_keyboard(),
        )

    @router.message(RegistrationFlow.phone, F.contact)
    async def accept_contact(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.contact:
            return
        if (
            message.contact.user_id is not None
            and message.contact.user_id != message.from_user.id
        ):
            await message.answer(texts.INVALID_PHONE)
            return
        phone = normalize_phone(message.contact.phone_number)
        if not phone:
            await message.answer(texts.INVALID_PHONE)
            return
        await db.save_phone(
            message.from_user.id, message.from_user.username, phone
        )
        await state.set_state(RegistrationFlow.child)
        await message.answer(texts.ASK_CHILD, reply_markup=ReplyKeyboardRemove())

    @router.message(RegistrationFlow.phone, F.text)
    async def accept_phone(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            return
        phone = normalize_phone(message.text)
        if not phone:
            await message.answer(texts.INVALID_PHONE)
            return
        await db.save_phone(
            message.from_user.id, message.from_user.username, phone
        )
        await state.set_state(RegistrationFlow.child)
        await message.answer(texts.ASK_CHILD, reply_markup=ReplyKeyboardRemove())

    @router.message(RegistrationFlow.child, F.text)
    async def accept_child(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            return
        child = parse_child_data(message.text)
        if not child:
            await message.answer(texts.INVALID_CHILD)
            return
        code = await db.register_child_and_assign_code(
            message.from_user.id, child.name, child.birth_date
        )
        if not code:
            await message.answer(texts.NO_CODES)
            return
        await state.clear()
        await send_promo_and_offer(message, code)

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
        await callback.message.answer(
            f"<b>{collection.title}</b>\n\n{collection.description}",
            parse_mode=ParseMode.HTML,
            reply_markup=products_keyboard(collection),
        )
        await callback.message.answer(
            texts.final_promo(registration.promo_code),
            parse_mode=ParseMode.HTML,
            reply_markup=buy_keyboard(settings.ozon_url),
        )

    @router.message(Command("stats"))
    async def stats(message: Message) -> None:
        if not message.from_user or message.from_user.id not in settings.admin_telegram_ids:
            return
        available, issued = await db.stats()
        await message.answer(
            f"Промокоды:\nДоступно: {available}\nВыдано: {issued}"
        )

    @router.message(RegistrationFlow.child)
    async def invalid_child(message: Message) -> None:
        await message.answer(texts.INVALID_CHILD)

    @router.message(RegistrationFlow.phone)
    async def invalid_phone(message: Message) -> None:
        await message.answer(texts.INVALID_PHONE)

    return router
