import aiosqlite
from config import DB_PATH


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS movies (
                code TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                search_key TEXT NOT NULL,
                year INTEGER,
                quality TEXT,
                genre TEXT,
                file_id TEXT NOT NULL,
                poster_file_id TEXT,
                protect TEXT DEFAULT 'share',
                views INTEGER DEFAULT 0
            )
        """)
        try:
            await db.execute("ALTER TABLE movies ADD COLUMN kind TEXT DEFAULT 'movie'")
        except aiosqlite.OperationalError:
            pass  # ustun allaqachon bor
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_key ON movies(search_key)"
        )
        await db.execute("""
            CREATE TABLE IF NOT EXISTS parts (
                movie_code TEXT,
                part_no INTEGER,
                file_id TEXT,
                PRIMARY KEY (movie_code, part_no)
            )
        """)
        await db.execute(
            "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)"
        )
        await db.execute(
            "CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY)"
        )
        await db.execute("""
            CREATE TABLE IF NOT EXISTS promos (
                code TEXT PRIMARY KEY,
                days INTEGER,
                max_uses INTEGER,
                uses INTEGER DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS channels (
                chat_id TEXT PRIMARY KEY,
                link TEXT
            )
        """)
        await db.commit()


# ---------- Kinolar ----------

async def find_movie_by_key(search_key: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM movies WHERE search_key = ? OR code = ? LIMIT 1",
            (search_key, search_key),
        )
        row = await cur.fetchone()
        return dict(row) if row else None


async def get_movie_by_code(code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM movies WHERE code = ?", (code,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def add_movie(code, title, search_key, year, quality, genre,
                    file_id, poster_file_id, protect, kind="movie"):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO movies (code, title, search_key, year, quality, genre,
               file_id, poster_file_id, protect, kind)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (code, title, search_key, year, quality, genre,
             file_id, poster_file_id, protect, kind),
        )
        await db.commit()


async def delete_movie(code: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM parts WHERE movie_code = ?", (code,))
        cur = await db.execute("DELETE FROM movies WHERE code = ?", (code,))
        await db.commit()
        return cur.rowcount > 0


async def search_movies(key: str, limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM movies WHERE search_key LIKE ? OR code LIKE ? LIMIT ?",
            (f"%{key}%", f"%{key}%", limit),
        )
        return [dict(r) for r in await cur.fetchall()]


async def get_top_movies(limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM movies ORDER BY views DESC LIMIT ?", (limit,)
        )
        return [dict(r) for r in await cur.fetchall()]


async def get_genres():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT DISTINCT genre FROM movies "
            "WHERE genre IS NOT NULL AND genre != '' ORDER BY genre"
        )
        return [r[0] for r in await cur.fetchall()]


async def get_movies_by_genre(genre: str, limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM movies WHERE genre = ? LIMIT ?", (genre, limit)
        )
        return [dict(r) for r in await cur.fetchall()]


async def increment_views(code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE movies SET views = views + 1 WHERE code = ?", (code,)
        )
        await db.commit()


# ---------- Serial qismlari ----------

async def add_part(movie_code: str, part_no: int, file_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO parts (movie_code, part_no, file_id) VALUES (?,?,?)",
            (movie_code, part_no, file_id),
        )
        await db.commit()


async def next_part_no(movie_code: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT COALESCE(MAX(part_no), 0) + 1 FROM parts WHERE movie_code = ?",
            (movie_code,),
        )
        return (await cur.fetchone())[0]


async def get_parts(movie_code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT part_no, file_id FROM parts WHERE movie_code = ? ORDER BY part_no",
            (movie_code,),
        )
        return [dict(part_no=r[0], file_id=r[1]) for r in await cur.fetchall()]


# ---------- Sozlamalar ----------

async def get_setting(key: str, default=None):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = await cur.fetchone()
        return row[0] if row and row[0] != "" else default


async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        await db.commit()


# ---------- Adminlar ----------

async def is_db_admin(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT 1 FROM admins WHERE user_id = ?", (user_id,))
        return await cur.fetchone() is not None


async def add_admin(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (user_id,)
        )
        await db.commit()


async def remove_admin(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM admins WHERE user_id = ?", (user_id,))
        await db.commit()


async def list_admins():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM admins ORDER BY user_id")
        return [r[0] for r in await cur.fetchall()]


# ---------- Promokodlar ----------

async def add_promo(code: str, days: int, max_uses: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO promos (code, days, max_uses, uses) "
            "VALUES (?, ?, ?, COALESCE((SELECT uses FROM promos WHERE code = ?), 0))",
            (code, days, max_uses, code),
        )
        await db.commit()


# ---------- Majburiy kanallar ----------

async def add_channel(chat_id: str, link: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO channels (chat_id, link) VALUES (?, ?)",
            (chat_id, link),
        )
        await db.commit()


async def remove_channel(chat_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM channels WHERE chat_id = ?", (chat_id,))
        await db.commit()


async def list_channels():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT chat_id, link FROM channels")
        return [dict(chat_id=r[0], link=r[1]) for r in await cur.fetchall()]


# ---------- Statistika ----------

async def get_stats() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        movies = (await (await db.execute(
            "SELECT COUNT(*) FROM movies WHERE kind = 'movie' OR kind IS NULL"
        )).fetchone())[0]
        serials = (await (await db.execute(
            "SELECT COUNT(*) FROM movies WHERE kind = 'serial'"
        )).fetchone())[0]
        views = (await (await db.execute(
            "SELECT COALESCE(SUM(views), 0) FROM movies"
        )).fetchone())[0]
        admins = (await (await db.execute(
            "SELECT COUNT(*) FROM admins"
        )).fetchone())[0]
    return {"movies": movies, "serials": serials, "views": views, "admins": admins}
