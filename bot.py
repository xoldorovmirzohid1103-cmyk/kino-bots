import asyncio
import os

from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import StateFilter
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

from config import BOT_TOKEN
from database import init_db, find_movie_by_key
from utils import normalize_key, google_url
from admin import router as admin_router
from menu import router as menu_router, send_movie_card
from inline import router as inline_router

router = Router()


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


async def main():
    await init_db()
    await start_web_server()

    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()

    # Tartib muhim: admin, menyu, inline, eng oxirida shaxsiy qidiruv
    dp.include_router(admin_router)
    dp.include_router(menu_router)
    dp.include_router(inline_router)
    dp.include_router(router)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
