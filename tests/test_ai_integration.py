import pytest
import os
import sys
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
os.environ["MINIMAX_API_KEY"] = "test-key"
os.environ["MINIMAX_API_BASE"] = "https://api.minimax.chat/v1"

from src.sightflow_agent.ai_integration import MiniMaxClient


def test_two_phase_call_sequence():
    client = MiniMaxClient()
    calls = []

    def fake_post(url, **kwargs):
        calls.append(kwargs)
        mock_resp = Mock()
        mock_resp.ok = True
        mock_resp.json.return_value = {"choices": [{"message": {"content": "parsed"}}]}
        mock_resp.raise_for_status = Mock()
        return mock_resp

    client._post = fake_post
    result = client.two_phase_reply(
        ocr_text="test ocr",
        system_prompt="你是一个朋友",
        history=[{"role": "user", "content": "历史消息"}],
        parse_model="MiniMax-Text-01",
        reply_model="MiniMax-M2.7"
    )

    assert len(calls) == 2
    assert calls[0]["json"]["model"] == "MiniMax-Text-01"
    assert calls[1]["json"]["model"] == "MiniMax-M2.7"
    assert len(calls[1]["json"]["messages"]) == 3  # system + history + user
    assert result == "parsed"


def test_two_phase_reply_with_no_history():
    client = MiniMaxClient()
    calls = []

    def fake_post(url, **kwargs):
        calls.append(kwargs)
        mock_resp = Mock()
        mock_resp.ok = True
        mock_resp.json.return_value = {"choices": [{"message": {"content": "reply"}}]}
        mock_resp.raise_for_status = Mock()
        return mock_resp

    client._post = fake_post
    result = client.two_phase_reply(
        ocr_text="hello",
        system_prompt="你是一个朋友",
        history=[],
        parse_model="MiniMax-Text-01",
        reply_model="MiniMax-M2.7"
    )

    assert len(calls) == 2
    # 第二次调用只有 system + user（无历史）
    messages = calls[1]["json"]["messages"]
    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"