import os
import requests
from typing import List, Dict, Optional


class MiniMaxClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        parse_model: Optional[str] = None,
        reply_model: Optional[str] = None
    ):
        self.api_key = api_key or os.getenv("MINIMAX_API_KEY")
        self.base_url = base_url or os.getenv("MINIMAX_API_BASE", "https://api.minimax.chat/v1")
        self.parse_model = parse_model or os.getenv("MINIMAX_PARSE_MODEL", "MiniMax-M2.7")
        self.reply_model = reply_model or os.getenv("MINIMAX_REPLY_MODEL", "MiniMax-M2.7")

    def _post(self, url: str, **kwargs):
        return requests.post(url, **kwargs)

    def two_phase_reply(
        self,
        ocr_text: str,
        system_prompt: str,
        history: List[Dict],
        parse_model: Optional[str] = None,
        reply_model: Optional[str] = None
    ) -> str:
        # 第一次：轻量解析
        parse_result = self._call(
            model=parse_model or self.parse_model,
            messages=[{"role": "user", "content": f"提取最新一条对方消息，只返回内容：\n{ocr_text}"}],
            max_tokens=200
        )

        # 第二次：角色回复
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": parse_result})

        return self._call(
            model=reply_model or self.reply_model,
            messages=messages
        )

    def _call(self, model: str, messages: List[Dict], max_tokens: int = 1024) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {"model": model, "messages": messages, "max_tokens": max_tokens}
        resp = self._post(url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


__all__ = ["MiniMaxClient"]