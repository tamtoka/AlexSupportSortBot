import sqlite3
from contextlib import closing


class Messages:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY,
                    chat_id INTEGER NOT NULL,
                    telegram_message_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    category TEXT NOT NULL CHECK (category IN ('payment', 'technical', 'refund', 'other')),
                    confidence REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
                    UNIQUE (chat_id, telegram_message_id)
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS messages_user_history ON messages(user_id, id DESC)")

    def save(self, chat_id, message_id, user_id, text, classification):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                """
                INSERT INTO messages (chat_id, telegram_message_id, user_id, text, category, confidence)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (chat_id, telegram_message_id) DO NOTHING
                """,
                (chat_id, message_id, user_id, text, classification.category, classification.confidence),
            )

    def get(self, chat_id, message_id):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(
                "SELECT category, confidence FROM messages WHERE chat_id = ? AND telegram_message_id = ?",
                (chat_id, message_id),
            ).fetchone()

    def history(self, user_id):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(
                "SELECT text, category, confidence, created_at FROM messages WHERE user_id = ? ORDER BY id DESC LIMIT 5",
                (user_id,),
            ).fetchall()
