import re

from aiogram import Router, F, Bot
from aiogram.filters import Command, BaseFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from config import ADMIN_ID
from database import (
    is_db_admin, add_admin, remove_admin, list_admins,
    get_setting, set_setting,
    add_channel, remove_channel, list_channels,
    add_promo, add_movie, add_part, next_part_no,
    delete_movie, get_movie_by_code, get_stats,
)
from utils import normalize_key

router = Router()


async def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID or await is_db_admin(user_id)


class IsAdmin(BaseFilter):
    async def __call__(self, obj) -> bool:
        return await is_admin(obj.from_user.id)


# Bu router'dagi hamma handler faqat adminlar uchun ishlaydi
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class Flow(StatesGroup):
    video = State()
    title = State()
    code = State()
    year = State()
    quality = State()
    genre = State()
    protect = State()
    parts = State()
    del_code = State()
    ad = State()
    web = State()
    chan_add = State()
    chan_main = State()
    promo_code = State()
    promo_days = State()
    promo_uses = State()
    admin_add = State()


# ---------- Klaviaturalar ----------

def kb(rows):
    return InlineKeyboardMarkup(inline_keyboard=rows)


def btn(text: str, data: str):
    return InlineKeyboardButton(text=text, callback_data=data)


def menu_kb():
    return kb([
        [btn("🎬 Kino qo'shish", "adm:add:movie"), btn("📺 Serial qo'shish", "adm:add:serial")],
        [btn("🗑 Kino o'chirish", "adm:del")],
        [btn("📢 Reklama", "adm:ad"), btn("🌐 Web havola", "adm:web")],
        [btn("💎 Premium bezak", "adm:premium")],
        [btn("📡 Kanallar", "adm:chan")],
        [btn("🎟 Promokod", "adm:promo")],
        [btn("👮 Adminlar", "adm:admins")],
        [btn("📊 Statistika", "adm:stats")],
    ])


def cancel_kb():
    return kb([[btn("❌ Bekor qilish", "adm:cancel")]])


def done_kb():
    return kb([[btn("🏁 Tugatish", "adm:done")]])


def protect_kb():
    return kb([
        [btn("✅ Ulashish mumkin", "adm:prot:share")],
        [btn("🔒 Ulashib bo'lmaydi", "adm:prot:no_share")],
        [btn("💎 Faqat pullik", "adm:prot:paid")],
    ])


def channel_menu_kb():
    return kb([
        [btn("➕ Kanal qo'shish", "adm:chan_add")],
        [btn("⭐ Asosiy kanal", "adm:chan_main")],
        [btn("📋 Kanallar ro'yxati", "adm:chan_list")],
        [btn("⬅️ Orqaga", "adm:back")],
    ])


# ---------- Kanalga e'lon ----------

async def publish(bot: Bot, code: str) -> str:
    channel = await get_setting("main_channel")
    if not channel:
        return "ℹ️ Asosiy kanal sozlanmagan, e'lon qilinmadi."
    movie = await get_movie_by_code(code)
    me = await bot.get_me()
    text = (
        f"🎬 <b>{movie['title']}</b>\n"
        f"📺 {movie.get('quality') or '-'} | 🎭 {movie.get('genre') or '-'} "
        f"| 📅 {movie.get('year') or '-'}"
    )
    markup = kb([[
        btn("▶️ Botda ko'rish", f"https://t.me/{me.username}?start=code_{code}")
    ]])
    try:
        await bot.send_message(channel, text, parse_mode="HTML", reply_markup=markup)
        return "📢 Kanalga e'lon qilindi."
    except Exception as e:
        return f"⚠️ Kanalga yuborilmadi: {e}"


# ---------- Umumiy ----------

@router.message(Command("admin"))
async def admin_home(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("🛠 Admin panel", reply_markup=menu_kb())


@router.message(Command("cancel"))
async def cancel_cmd(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Bekor qilindi.", reply_markup=menu_kb())


@router.callback_query(F.data.in_({"adm:cancel", "adm:back"}))
async def cancel_cb(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.answer("🛠 Admin panel", reply_markup=menu_kb())
    await call.answer()


# ---------- Kino / serial qo'shish ----------

@router.callback_query(F.data.in_({"adm:add:movie", "adm:add:serial"}))
async def add_start(call: CallbackQuery, state: FSMContext):
    kind = "serial" if call.data.endswith("serial") else "movie"
    await state.clear()
    await state.update_data(kind=kind)
    await state.set_state(Flow.video)
    text = (
        "📺 Serialning 1-qism videosini yuboring:"
        if kind == "serial" else "🎥 Kino videosini yuboring:"
    )
    await call.message.answer(text, reply_markup=cancel_kb())
    await call.answer()


@router.message(Flow.video, F.video)
async def add_video(message: Message, state: FSMContext):
    await state.update_data(file_id=message.video.file_id)
    await state.set_state(Flow.title)
    await message.answer("📝 Nomini yozing:", reply_markup=cancel_kb())


@router.message(Flow.video)
async def add_video_wrong(message: Message):
    await message.answer("❌ Iltimos, video yuboring.", reply_markup=cancel_kb())


@router.message(Flow.title, F.text)
async def add_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(Flow.code)
    await message.answer(
        "🔢 Kodini yozing (faqat raqam, masalan 2046):", reply_markup=cancel_kb()
    )


@router.message(Flow.code, F.text)
async def add_code(message: Message, state: FSMContext):
    code = message.text.strip()
    if not code.isdigit():
        return await message.answer("❌ Kod faqat raqamlardan iborat bo'lsin.")
    if await get_movie_by_code(code):
        return await message.answer("❌ Bu kod band. Boshqa kod yozing.")
    await state.update_data(code=code)
    await state.set_state(Flow.year)
    await message.answer("📅 Yilini yozing (masalan 2026):", reply_markup=cancel_kb())


@router.message(Flow.year, F.text)
async def add_year(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        return await message.answer("❌ Yil raqam bo'lsin.")
    await state.update_data(year=int(message.text.strip()))
    await state.set_state(Flow.quality)
    await message.answer("📺 Sifatini yozing (masalan 720p):", reply_markup=cancel_kb())


@router.message(Flow.quality, F.text)
async def add_quality(message: Message, state: FSMContext):
    await state.update_data(quality=message.text.strip())
    await state.set_state(Flow.genre)
    await message.answer("🎭 Janrini yozing (masalan drama):", reply_markup=cancel_kb())


@router.message(Flow.genre, F.text)
async def add_genre(message: Message, state: FSMContext):
    await state.update_data(genre=message.text.strip())
    await state.set_state(Flow.protect)
    await message.answer("🛡 Himoyani tanlang:", reply_markup=protect_kb())


@router.callback_query(Flow.protect, F.data.startswith("adm:prot:"))
async def add_protect(call: CallbackQuery, state: FSMContext, bot: Bot):
    protect = call.data.removeprefix("adm:prot:")
    d = await state.get_data()

    await add_movie(
        code=d["code"],
        title=d["title"],
        search_key=normalize_key(d["title"]),
        year=d["year"],
        quality=d["quality"],
        genre=d["genre"],
        file_id=d["file_id"],
        poster_file_id=None,
        protect=protect,
        kind=d["kind"],
    )

    if d["kind"] == "serial":
        await add_part(d["code"], 1, d["file_id"])
        await state.set_state(Flow.parts)
        await call.message.answer(
            "✅ 1-qism saqlandi. Keyingi qism videosini yuboring, "
            "yoki tugatish tugmasini bosing.",
            reply_markup=done_kb(),
        )
    else:
        await state.clear()
        note = await publish(bot, d["code"])
        await call.message.answer(
            f"✅ Saqlandi: {d['title']} (kod: {d['code']})\n{note}",
            reply_markup=menu_kb(),
        )
    await call.answer()


@router.message(Flow.parts, F.video)
async def add_part_video(message: Message, state: FSMContext):
    d = await state.get_data()
    n = await next_part_no(d["code"])
    await add_part(d["code"], n, message.video.file_id)
    await message.answer(
        f"✅ {n}-qism saqlandi. Keyingi qism yoki tugatish.",
        reply_markup=done_kb(),
    )


@router.message(Flow.parts)
async def add_part_wrong(message: Message):
    await message.answer(
        "❌ Qism videosini yuboring yoki tugatish tugmasini bosing.",
        reply_markup=done_kb(),
    )


@router.callback_query(Flow.parts, F.data == "adm:done")
async def parts_done(call: CallbackQuery, state: FSMContext, bot: Bot):
    d = await state.get_data()
    await state.clear()
    note = await publish(bot, d["code"])
    await call.message.answer(
        f"🏁 Serial saqlandi: {d['title']} (kod: {d['code']})\n{note}",
        reply_markup=menu_kb(),
    )
    await call.answer()


# ---------- Kino o'chirish ----------

@router.callback_query(F.data == "adm:del")
async def del_start(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(Flow.del_code)
    await call.message.answer(
        "🗑 O'chiriladigan kino kodini yozing:", reply_markup=cancel_kb()
    )
    await call.answer()


@router.message(Flow.del_code, F.text)
async def del_code(message: Message, state: FSMContext):
    ok = await delete_movie(message.text.strip())
    await state.clear()
    await message.answer(
        "✅ O'chirildi." if ok else "❌ Bunday kod topilmadi.",
        reply_markup=menu_kb(),
    )


# ---------- Reklama ----------

@router.callback_query(F.data == "adm:ad")
async def ad_start(call: CallbackQuery, state: FSMContext):
    current = await get_setting("ad_text") or "yo'q"
    await state.clear()
    await state.set_state(Flow.ad)
    await call.message.answer(
        f"📢 Hozirgi reklama: {current}\n\n"
        "Yangi matnni yozing. Reklamani o'chirish uchun: o'chirish",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(Flow.ad, F.text)
async def ad_save(message: Message, state: FSMContext):
    text = message.text.strip()
    if text.lower() == "o'chirish":
        await set_setting("ad_text", "")
        msg = "✅ Reklama o'chirildi."
    else:
        await set_setting("ad_text", text)
        msg = "✅ Reklama saqlandi."
    await state.clear()
    await message.answer(msg, reply_markup=menu_kb())


# ---------- Web havola ----------

@router.callback_query(F.data == "adm:web")
async def web_start(call: CallbackQuery, state: FSMContext):
    current = await get_setting("web_url") or "yo'q"
    await state.clear()
    await state.set_state(Flow.web)
    await call.message.answer(
        f"🌐 Hozirgi havola: {current}\n\n"
        "Yangi havolani yozing (http:// yoki https:// bilan). "
        "O'chirish uchun: off",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(Flow.web, F.text)
async def web_save(message: Message, state: FSMContext):
    url = message.text.strip()
    if url.lower() == "off":
        await set_setting("web_url", "")
        msg = "✅ Web havola o'chirildi."
    elif url.startswith(("http://", "https://")) and len(url) > 10:
        await set_setting("web_url", url)
        msg = "✅ Web havola saqlandi."
    else:
        return await message.answer("❌ Havola http:// yoki https:// bilan boshlansin.")
    await state.clear()
    await message.answer(msg, reply_markup=menu_kb())


# ---------- Premium bezaklar ----------

@router.callback_query(F.data == "adm:premium")
async def premium_toggle(call: CallbackQuery):
    now = await get_setting("premium", "0")
    new = "0" if now == "1" else "1"
    await set_setting("premium", new)
    status = "yoqildi ✅" if new == "1" else "o'chirildi ❌"
    await call.message.answer(
        f"💎 Premium bezaklar {status}.\n"
        "Eslatma: bezaklar faqat bot egasi Premium bo'lsa ko'rinadi.",
        reply_markup=menu_kb(),
    )
    await call.answer()


# ---------- Kanallar ----------

@router.callback_query(F.data == "adm:chan")
async def chan_menu(call: CallbackQuery):
    await call.message.answer("📡 Kanallar bo'limi", reply_markup=channel_menu_kb())
    await call.answer()


@router.callback_query(F.data == "adm:chan_add")
async def chan_add_start(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(Flow.chan_add)
    await call.message.answer(
        "Majburiy kanalni shu ko'rinishda yozing:\n"
        "@kanal https://t.me/kanal",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(Flow.chan_add, F.text)
async def chan_add_save(message: Message, state: FSMContext):
    parts = message.text.strip().split(maxsplit=1)
    if len(parts) != 2 or not parts[1].startswith(("http://", "https://")):
        return await message.answer("❌ Format: @kanal https://t.me/kanal")
    chat_id, link = parts
    if not (chat_id.startswith("@") or chat_id.startswith("-100")):
        return await message.answer("❌ Kanal @username yoki -100... ID bo'lsin.")
    await add_channel(chat_id, link)
    await state.clear()
    await message.answer("✅ Kanal qo'shildi.", reply_markup=menu_kb())


@router.callback_query(F.data == "adm:chan_main")
async def chan_main_start(call: CallbackQuery, state: FSMContext):
    current = await get_setting("main_channel") or "yo'q"
    await state.clear()
    await state.set_state(Flow.chan_main)
    await call.message.answer(
        f"⭐ Hozirgi asosiy kanal: {current}\n\n"
        "Yangi asosiy kanalni yozing (@kanal yoki -100... ID). "
        "Bot u kanalda admin bo'lishi kerak.",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(Flow.chan_main, F.text)
async def chan_main_save(message: Message, state: FSMContext):
    value = message.text.strip()
    if not (value.startswith("@") or value.startswith("-100")):
        return await message.answer("❌ @kanal yoki -100... ID yozing.")
    await set_setting("main_channel", value)
    await state.clear()
    await message.answer("✅ Asosiy kanal saqlandi.", reply_markup=menu_kb())


@router.callback_query(F.data == "adm:chan_list")
async def chan_list(call: CallbackQuery):
    channels = await list_channels()
    rows = [[btn(f"🗑 {c['chat_id']}", f"adm:chan_del:{c['chat_id']}")] for c in channels]
    rows.append([btn("⬅️ Orqaga", "adm:back")])
    text = (
        "📋 Majburiy kanallar (o'chirish uchun bosing):"
        if channels else "📋 Majburiy kanallar yo'q."
    )
    await call.message.answer(text, reply_markup=kb(rows))
    await call.answer()


@router.callback_query(F.data.startswith("adm:chan_del:"))
async def chan_del(call: CallbackQuery):
    chat_id = call.data.removeprefix("adm:chan_del:")
    await remove_channel(chat_id)
    await call.message.answer(f"🗑 O'chirildi: {chat_id}", reply_markup=menu_kb())
    await call.answer()


# ---------- Promokodlar ----------

@router.callback_query(F.data == "adm:promo")
async def promo_start(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(Flow.promo_code)
    await call.message.answer(
        "🎟 Promokod nomini yozing (lotin harf va raqam, 3-32 belgi):",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(Flow.promo_code, F.text)
async def promo_code_save(message: Message, state: FSMContext):
    code = message.text.strip().upper()
    if not re.fullmatch(r"[A-Z0-9_]{3,32}", code):
        return await message.answer("❌ Faqat lotin harf, raqam va _ (3-32 belgi).")
    await state.update_data(promo=code)
    await state.set_state(Flow.promo_days)
    await message.answer("📅 Necha kunlik obuna beradi? (raqam)", reply_markup=cancel_kb())


@router.message(Flow.promo_days, F.text)
async def promo_days_save(message: Message, state: FSMContext):
    if not message.text.strip().isdigit() or int(message.text.strip()) <= 0:
        return await message.answer("❌ Musbat raqam yozing.")
    await state.update_data(days=int(message.text.strip()))
    await state.set_state(Flow.promo_uses)
    await message.answer("🔢 Necha marta ishlatish mumkin? (raqam)", reply_markup=cancel_kb())


@router.message(Flow.promo_uses, F.text)
async def promo_uses_save(message: Message, state: FSMContext):
    if not message.text.strip().isdigit() or int(message.text.strip()) <= 0:
        return await message.answer("❌ Musbat raqam yozing.")
    d = await state.get_data()
    uses = int(message.text.strip())
    await add_promo(d["promo"], d["days"], uses)
    await state.clear()
    await message.answer(
        f"✅ Promokod yaratildi: {d['promo']} ({d['days']} kun, {uses} marta)",
        reply_markup=menu_kb(),
    )


# ---------- Adminlar ----------

@router.callback_query(F.data == "adm:admins")
async def admins_list(call: CallbackQuery):
    rows = [[btn("➕ Admin qo'shish", "adm:admin_add")]]
    for uid in await list_admins():
        rows.append([btn(f"🗑 {uid}", f"adm:admin_del:{uid}")])
    rows.append([btn("⬅️ Orqaga", "adm:back")])
    await call.message.answer(
        f"👮 Adminlar (asosiy admin: {ADMIN_ID}).\nO'chirish uchun bosing:",
        reply_markup=kb(rows),
    )
    await call.answer()


@router.callback_query(F.data == "adm:admin_add")
async def admin_add_start(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(Flow.admin_add)
    await call.message.answer(
        "Yangi adminning Telegram ID raqamini yozing:", reply_markup=cancel_kb()
    )
    await call.answer()


@router.message(Flow.admin_add, F.text)
async def admin_add_save(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        return await message.answer("❌ ID faqat raqamlardan iborat bo'lsin.")
    await add_admin(int(message.text.strip()))
    await state.clear()
    await message.answer("✅ Admin qo'shildi.", reply_markup=menu_kb())


@router.callback_query(F.data.startswith("adm:admin_del:"))
async def admin_del(call: CallbackQuery):
    uid = int(call.data.removeprefix("adm:admin_del:"))
    if uid == ADMIN_ID:
        await call.answer("Asosiy adminni o'chirib bo'lmaydi", show_alert=True)
        return
    await remove_admin(uid)
    await call.message.answer(f"🗑 Admin o'chirildi: {uid}", reply_markup=menu_kb())
    await call.answer()


# ---------- Statistika ----------

@router.callback_query(F.data == "adm:stats")
async def stats(call: CallbackQuery):
    s = await get_stats()
    await call.message.answer(
        f"📊 Statistika\n"
        f"🎬 Kinolar: {s['movies']}\n"
        f"📺 Seriallar: {s['serials']}\n"
        f"👁 Jami ko'rishlar: {s['views']}\n"
        f"👮 Adminlar: {s['admins']}",
        reply_markup=menu_kb(),
    )
    await call.answer()
