from aiogram import Router, Bot
from aiogram.types import (
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from database import search_movies
from utils import normalize_key

router = Router()


@router.inline_query()
async def inline_search(query: InlineQuery, bot: Bot):
    text = query.query.strip()
    if not text:
        await query.answer(
            [],
            cache_time=5,
            switch_pm_text="Kino nomi yoki kodini yozing",
            switch_pm_parameter="start",
        )
        return

    movies = await search_movies(normalize_key(text), limit=30)
    me = await bot.get_me()

    results = []
    for m in movies:
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text="▶️ Botda ko'rish",
                url=f"https://t.me/{me.username}?start=code_{m['code']}",
            )
        ]])
        results.append(InlineQueryResultArticle(
            id=m["code"],
            title=m["title"],
            description=f"Kod: {m['code']} | {m.get('year') or '-'} | {m.get('quality') or '-'}",
            input_message_content=InputTextMessageContent(
                message_text=f"🎬 {m['title']}\nKod: {m['code']}"
            ),
            reply_markup=kb,
        ))

    await query.answer(results, cache_time=5, is_personal=True)
