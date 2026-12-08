from aiogram import Router, F
from aiogram.filters import CommandStart, CommandObject, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from database import (
    get_movie_by_code,
    search_movies,
    get_top_movies,
    get_genres,
    get_movies_by_genre,
    increment_views,
)
from utils import normalize_key, google_url

router = Router()


class Search(StatesGroup):
    waiting = State()


def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Kino qidirish", callback_data="menu:search")],
        [InlineKeyboardButton(text="🎭 Janrlar", callback_data="menu:genres")],
        [InlineKeyboardButton(text="🔥 Top kinolar", callback_data="menu:top")],
        [InlineKeyboardButton(text="💎 Obuna", callback_data="menu:sub")],
    ])


def back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="menu:back")],
    ])


def movies_list_kb(movies: list[dict]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"{m['title']} ({m['code']})",
                              callback_data=f"open:{m['code']}")]
        for m in movies
    ]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="menu:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def movie_card_kb(code: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="▶️ Ko'rish", callback_data=f"watch:{code}")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="menu:back")],
    ])


async def send_movie_card(message: Message, movie: dict):
    caption = (
        f"🎬 <b>{movie['title']}</b>\n"
        f"📺 Sifat: {movie.get('quality') or '-'}\n"
        f"🎭 Janr: {movie.get('genre') or '-'}\n"
        f"📅 Yil: {movie.get('year') or '-'}"
    )
    await message.answer(
        caption,
        parse_mode="HTML",
        reply_markup=movie_card_kb(movie["code"]),
    )


@router.message(CommandStart())
async def start(message: Message, command: CommandObject):
    arg = command.args or ""
    if arg.startswith("code_"):
        movie = await get_movie_by_code(arg.removeprefix("code_"))
        if movie:
            await send_movie_card(message, movie)
            return
        await message.answer("❌ Bunday kodli kino topilmadi.")
        return
    await message.answer(
        "🎬 Xush kelibsiz! Quyidagi bo'limlardan birini tanlang.",
        reply_markup=main_menu_kb(),
    )


@router.message(Command("menu"))
async def menu_cmd(message: Message):
    await message.answer("🏠 Asosiy menyu", reply_markup=main_menu_kb())


@router.callback_query(F.data == "menu:back")
async def back(call: CallbackQuery, state: FSMContext):
    await state.clear()
    try:
        await call.message.delete()
    except Exception:
        pass
    await call.answer()


@router.callback_query(F.data == "menu:search")
async def search_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(Search.waiting)
    await call.message.answer(
        "🔍 Kino nomini yoki kodini yozing:", reply_markup=back_kb()
    )
    await call.answer()


@router.message(Search.waiting, F.text)
async def search_text(message: Message, state: FSMContext):
    await state.clear()
    text = message.text.strip()
    movies = await search_movies(normalize_key(text), limit=10)
    if not movies:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔎 Google'da qidirish", url=google_url(text))],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="menu:back")],
        ])
        await message.answer("❌ Topilmadi.", reply_markup=kb)
        return
    await message.answer(
        f"🔍 Natijalar: {len(movies)} ta", reply_markup=movies_list_kb(movies)
    )


@router.callback_query(F.data == "menu:genres")
async def genres(call: CallbackQuery):
    items = await get_genres()
    if not items:
        await call.answer("Janrlar hali qo'shilmagan", show_alert=True)
        return
    rows = [[InlineKeyboardButton(text=g, callback_data=f"genre:{g}")] for g in items[:50]]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="menu:back")])
    await call.message.answer(
        "🎭 Janrni tanlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await call.answer()


@router.callback_query(F.data.startswith("genre:"))
async def genre_movies(call: CallbackQuery):
    genre = call.data.removeprefix("genre:")
    movies = await get_movies_by_genre(genre, limit=10)
    await call.message.answer(f"🎭 {genre}", reply_markup=movies_list_kb(movies))
    await call.answer()


@router.callback_query(F.data == "menu:top")
async def top(call: CallbackQuery):
    movies = await get_top_movies(limit=10)
    if not movies:
        await call.answer("Hali kinolar yo'q", show_alert=True)
        return
    await call.message.answer("🔥 Top kinolar:", reply_markup=movies_list_kb(movies))
    await call.answer()


@router.callback_query(F.data == "menu:sub")
async def sub(call: CallbackQuery):
    await call.message.answer(
        "💎 Obuna bo'limi tez orada qo'shiladi.", reply_markup=back_kb()
    )
    await call.answer()


@router.callback_query(F.data.startswith("open:"))
async def open_movie(call: CallbackQuery):
    movie = await get_movie_by_code(call.data.removeprefix("open:"))
    if not movie:
        await call.answer("Kino topilmadi", show_alert=True)
        return
    await send_movie_card(call.message, movie)
    await call.answer()


@router.callback_query(F.data.startswith("watch:"))
async def watch(call: CallbackQuery):
    code = call.data.removeprefix("watch:")
    movie = await get_movie_by_code(code)
    if not movie:
        await call.answer("Kino topilmadi", show_alert=True)
        return
    await increment_views(code)
    await call.message.answer_video(
        video=movie["file_id"],
        protect_content=(movie.get("protect") == "no_share"),
    )
    await call.answer()
