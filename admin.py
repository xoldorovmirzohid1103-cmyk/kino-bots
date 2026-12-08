from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from config import ADMIN_ID
from database import add_movie, get_movie_by_code
from utils import normalize_key

router = Router()


class AddMovie(StatesGroup):
    video = State()
    title = State()
    code = State()
    year = State()
    quality = State()
    genre = State()
    protect = State()


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


def admin_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎬 Kino qo'shish", callback_data="adm:add")],
    ])


def protect_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Ulashish mumkin", callback_data="prot:share")],
        [InlineKeyboardButton(text="🔒 Ulashib bo'lmaydi", callback_data="prot:no_share")],
        [InlineKeyboardButton(text="💎 Faqat pullik", callback_data="prot:paid")],
    ])


@router.message(Command("admin"))
async def admin_cmd(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer("🛠 Admin panel", reply_markup=admin_menu_kb())


@router.callback_query(F.data == "adm:add")
async def add_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return await call.answer()
    await state.set_state(AddMovie.video)
    await call.message.answer("🎥 Kino videosini yuboring:")
    await call.answer()


@router.message(AddMovie.video, F.video)
async def add_video(message: Message, state: FSMContext):
    await state.update_data(file_id=message.video.file_id)
    await state.set_state(AddMovie.title)
    await message.answer("📝 Kino nomini yozing:")


@router.message(AddMovie.title, F.text)
async def add_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(AddMovie.code)
    await message.answer("🔢 Kino kodini yozing (masalan 2046):")


@router.message(AddMovie.code, F.text)
async def add_code(message: Message, state: FSMContext):
    code = message.text.strip()
    if not code.isdigit():
        return await message.answer("❌ Kod faqat raqamlardan iborat bo'lsin.")
    if await get_movie_by_code(code):
        return await message.answer("❌ Bu kod band. Boshqa kod yozing.")
    await state.update_data(code=code)
    await state.set_state(AddMovie.year)
    await message.answer("📅 Yilini yozing (masalan 2026):")


@router.message(AddMovie.year, F.text)
async def add_year(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        return await message.answer("❌ Yil raqam bo'lsin.")
    await state.update_data(year=int(message.text.strip()))
    await state.set_state(AddMovie.quality)
    await message.answer("📺 Sifatini yozing (masalan 720p):")


@router.message(AddMovie.quality, F.text)
async def add_quality(message: Message, state: FSMContext):
    await state.update_data(quality=message.text.strip())
    await state.set_state(AddMovie.genre)
    await message.answer("🎭 Janrini yozing (masalan drama):")


@router.message(AddMovie.genre, F.text)
async def add_genre(message: Message, state: FSMContext):
    await state.update_data(genre=message.text.strip())
    await state.set_state(AddMovie.protect)
    await message.answer("🛡 Himoyani tanlang:", reply_markup=protect_kb())


@router.callback_query(AddMovie.protect, F.data.startswith("prot:"))
async def add_protect(call: CallbackQuery, state: FSMContext):
    protect = call.data.removeprefix("prot:")
    data = await state.get_data()

    await add_movie(
        code=data["code"],
        title=data["title"],
        search_key=normalize_key(data["title"]),
        year=data["year"],
        quality=data["quality"],
        genre=data["genre"],
        file_id=data["file_id"],
        poster_file_id=None,
        protect=protect,
    )
    await state.clear()
    await call.message.answer(f"✅ Saqlandi: {data['title']} (kod: {data['code']})")
    await call.answer()
