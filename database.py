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
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_key ON movies(search_key)"
        )
        await db.commit()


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
                    file_id, poster_file_id, protect):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO movies (code, title, search_key, year, quality, genre,
               file_id, poster_file_id, protect)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (code, title, search_key, year, quality, genre,
             file_id, poster_file_id, protect),
        )
        await db.commit()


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
