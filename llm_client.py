"""
Vodex Mem0 MVP v2 — LLM Client
==================================
Model-swappable OpenAI-compatible client with latency tracking.
"""

import logging
import time
from typing import Dict, List, Optional

from openai import OpenAI

from config import LLMConfig
from models import CallSession

logger = logging.getLogger(__name__)


class LLMClient:

    def __init__(self, config: LLMConfig):
        self.config = config
        self.client = OpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=config.timeout,
        )

    def chat(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict:
        model = model or self.config.model
        temperature = temperature if temperature is not None else self.config.temperature
        max_tokens = max_tokens or self.config.max_tokens

        start = time.time()
        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        latency_ms = (time.time() - start) * 1000

        return {
            "content": response.choices[0].message.content,
            "model": response.model,
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            },
            "latency_ms": round(latency_ms, 1),
            "finish_reason": response.choices[0].finish_reason,
        }

    def chat_with_session(self, session: CallSession, model: Optional[str] = None) -> Dict:
        return self.chat(session.get_openai_messages(), model=model)
