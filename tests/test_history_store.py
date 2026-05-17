import pytest
import tempfile
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from src.sightflow_agent.storage.history_store import HistoryStore


@pytest.fixture
def db_path():
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        path = f.name
    yield path
    os.unlink(path)


def test_add_and_get_history(db_path):
    store = HistoryStore(db_path)
    store.add_message("张三", "user", "你好")
    store.add_message("张三", "assistant", "你好呀")

    history = store.get_history("张三")
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"


def test_ocr_hash_save_and_get(db_path):
    store = HistoryStore(db_path)
    store.save_ocr_hash("张三", "abc123")
    assert store.get_ocr_hash("张三") == "abc123"


def test_ocr_hash_update(db_path):
    store = HistoryStore(db_path)
    store.save_ocr_hash("张三", "abc123")
    store.save_ocr_hash("张三", "def456")
    assert store.get_ocr_hash("张三") == "def456"


def test_get_history_respects_limit(db_path):
    store = HistoryStore(db_path)
    for i in range(30):
        store.add_message("张三", "user", f"msg{i}")
    history = store.get_history("张三", limit=10)
    assert len(history) == 10