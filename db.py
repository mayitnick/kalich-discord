import sqlite3

DB_PATH = "data.db"


def get_connection() -> sqlite3.Connection:
    """Возвращает подключение к локальной базе SQLite."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Создаёт таблицы в базе данных, если их ещё нет."""
    with get_connection() as conn:
        # Таблица предупреждений (/warn)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS warns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                moderator_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
        """)

        # Таблица временных ролей (/temprole)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS temproles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                expires_at INTEGER NOT NULL
            )
        """)

        # Таблица напоминаний (/reminder)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                remind_at INTEGER NOT NULL
            )
        """)

        # Таблица тапперов (персонажей для проксирования)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tuppers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                prefix TEXT NOT NULL,
                avatar_url TEXT
            )
        """)

        # Таблица дней рождения (/birthday)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS birthdays (
                user_id INTEGER PRIMARY KEY,
                day INTEGER NOT NULL,
                month INTEGER NOT NULL
            )
        """)

        # Таблица настроек сервера (префикс и т.д.)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id INTEGER PRIMARY KEY,
                prefix TEXT NOT NULL DEFAULT '!'
            )
        """)

        # Таблица приветствий (/welcomer)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS welcomer_settings (
                guild_id INTEGER PRIMARY KEY,
                channel_id INTEGER NOT NULL,
                message TEXT NOT NULL
            )
        """)

        # Таблица автопубликации в новостных каналах (/autopublish)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS autopublish_channels (
                channel_id INTEGER PRIMARY KEY
            )
        """)

        # Таблица настроек Starboard (/starboard)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS starboard_settings (
                guild_id INTEGER PRIMARY KEY,
                channel_id INTEGER NOT NULL,
                threshold INTEGER NOT NULL DEFAULT 5
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS starboard_posts (
                original_msg_id INTEGER PRIMARY KEY,
                starboard_msg_id INTEGER NOT NULL
            )
        """)

        # Таблица временных голосовых каналов (/tempvoice)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tempvoice_settings (
                guild_id INTEGER PRIMARY KEY,
                lobby_channel_id INTEGER NOT NULL,
                name_template TEXT NOT NULL DEFAULT '🎙️ {user}',
                default_limit INTEGER NOT NULL DEFAULT 0,
                category_id INTEGER,
                panel_text TEXT NOT NULL DEFAULT 'Привет, {user}! Это твоя личная комната'
            )
        """)
        # Безопасная миграция для существующих баз
        for col_sql in [
            "ALTER TABLE tempvoice_settings ADD COLUMN name_template TEXT NOT NULL DEFAULT '🎙️ {user}'",
            "ALTER TABLE tempvoice_settings ADD COLUMN default_limit INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE tempvoice_settings ADD COLUMN category_id INTEGER",
            "ALTER TABLE tempvoice_settings ADD COLUMN panel_text TEXT NOT NULL DEFAULT 'Привет, {user}! Это твоя личная комната'",
        ]:
            try:
                conn.execute(col_sql)
            except sqlite3.OperationalError:
                pass
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tempvoice_channels (
                channel_id INTEGER PRIMARY KEY,
                owner_id INTEGER NOT NULL
            )
        """)

        # Таблица анонимных признаний (/confess)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS confessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
        """)
        conn.commit()


def get_guild_prefix(guild_id: int | None) -> str:
    """Возвращает префикс сервера (по умолчанию '!')."""
    if not guild_id:
        return "!"
    with get_connection() as conn:
        row = conn.execute(
            "SELECT prefix FROM guild_settings WHERE guild_id = ?",
            (guild_id,)
        ).fetchone()
    return row["prefix"] if row else "!"


def set_guild_prefix(guild_id: int, prefix: str):
    """Сохраняет новый префикс для сервера."""
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO guild_settings (guild_id, prefix) VALUES (?, ?)",
            (guild_id, prefix)
        )
        conn.commit()
