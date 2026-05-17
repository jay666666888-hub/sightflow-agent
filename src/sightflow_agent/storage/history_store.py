import sqlite3
import hashlib
import re
import time as time_module
from pathlib import Path
from typing import Optional, List, Dict


def normalize_text(text: str) -> str:
    """去掉时间戳等不稳定字符"""
    return re.sub(r'\d{1,2}:\d{2}', '', text).strip()


def ocr_fingerprint(text: str) -> str:
    """归一化后的 md5 哈希"""
    return hashlib.md5(normalize_text(text).encode()).hexdigest()


class HistoryStore:
    def __init__(self, db_path: str):
        self.db = sqlite3.connect(db_path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                contact TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_contact_time ON chat_history(contact, timestamp DESC);

            CREATE TABLE IF NOT EXISTS ocr_state (
                contact TEXT PRIMARY KEY,
                hash TEXT NOT NULL,
                updated_at INTEGER NOT NULL
            );
        """)

    def add_message(self, contact: str, role: str, content: str) -> None:
        self.db.execute(
            "INSERT INTO chat_history (contact, role, content, timestamp) VALUES (?, ?, ?, ?)",
            (contact, role, content, time_module.time_ns() // 1_000_000)
        )
        self.db.commit()

    def get_history(self, contact: str, limit: int = 20) -> List[Dict]:
        cur = self.db.execute(
            "SELECT role, content FROM chat_history WHERE contact = ? ORDER BY timestamp ASC LIMIT ?",
            (contact, limit)
        )
        return [{"role": r[0], "content": r[1]} for r in cur.fetchall()]

    def save_ocr_hash(self, contact: str, hash: str) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO ocr_state (contact, hash, updated_at) VALUES (?, ?, ?)",
            (contact, hash, time_module.time_ns() // 1_000_000)
        )
        self.db.commit()

    def get_ocr_hash(self, contact: str) -> Optional[str]:
        cur = self.db.execute("SELECT hash FROM ocr_state WHERE contact = ?", (contact,))
        row = cur.fetchone()
        return row[0] if row else None