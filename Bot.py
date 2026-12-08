import asyncio
import os

from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart, CommandObject, StateFilter
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from config import BOT_TOKEN
from database import init_db, find_movie_by_key, get_movie_by_code
from utils import normalize_key, google_url
from admin import router as admin_router

router = Router()


# ---------- Kino kartasi ----------

def movie_card_kb(code: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="▶️ Ko'rish", callback_data=f"watch:{code}")],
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


# ---------- Foydalanuvchi handler'lari ----------

@router.message(CommandStart(deep_link=True))
async def start_with_code(message: Message, command: CommandObject):
    arg = command.args or ""
    if arg.startswith("code_"):
        movie = await get_movie_by_code(arg.removeprefix("code_"))
        if movie:
            await send_movie_card(message, movie)
            return
    await message.answer("❌ Bunday kodli kino topilmadi.")


@router.message(CommandStart())
async def start(message: Message):
    await message.answer("🎬 Kino nomini yoki kodini yuboring.")


@router.callback_query(F.data.startswith("watch:"))
async def watch_movie(call: CallbackQuery):
    code = call.data.removeprefix("watch:")
    movie = await get_movie_by_code(code)
    if not movie:
        await call.answer("Kino topilmadi", show_alert=True)
        return
    await call.message.answer_video(video=movie["file_id"])
    await call.answer()


@router.message(F.chat.type == "private", F.text, StateFilter(None))
async def private_search(message: Message):
    text = message.text.strip()
    if text.startswith("/"):
        return

    movie = await find_movie_by_key(normalize_key(text))
    if movie:
        await send_movie_card(message, movie)
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔎 Google'da qidirish", url=google_url(text))]
    ])
    await message.answer("❌ Bu nom bo'yicha kino topilmadi.", reply_markup=kb)


# ---------- Render uchun HTTP server ----------

async def health(request: web.Request) -> web.Response:
    return web.Response(text="OK")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "10000"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


# ---------- Ishga tushirish ----------

async def main():
    await init_db()
    await start_web_server()

    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()

    # Admin router birinchi bo'lishi shart, aks holda admin matnlari
    # foydalanuvchi qidiruviga tushib ketadi.
    dp.include_router(admin_router)
    dp.include_router(router)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
