"""
Vodex Mem0 MVP v2 — Configuration
====================================
All settings from environment variables. Zero hardcoded secrets.
"""

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LLMConfig:
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4.1-mini"
    temperature: float = 0.7
    max_tokens: int = 300
    timeout: int = 10

    @classmethod
    def from_env(cls) -> "LLMConfig":
        return cls(
            api_key=os.getenv("OPENAI_API_KEY", ""),
            base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
            model=os.getenv("LLM_MODEL", "gpt-4.1-mini"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "300")),
            timeout=int(os.getenv("LLM_TIMEOUT", "10")),
        )


@dataclass
class Mem0Config:
    api_key: str = ""
    org_id: Optional[str] = None
    project_id: Optional[str] = None
    search_top_k: int = 5
    search_threshold: float = 0.1
    enable_rerank: bool = True
    enable_graph: bool = False
    version: str = "v2"
    app_id: str = "vodex"

    @classmethod
    def from_env(cls) -> "Mem0Config":
        return cls(
            api_key=os.getenv("MEM0_API_KEY", ""),
            org_id=os.getenv("MEM0_ORG_ID"),
            project_id=os.getenv("MEM0_PROJECT_ID"),
            search_top_k=int(os.getenv("MEM0_SEARCH_TOP_K", "5")),
            search_threshold=float(os.getenv("MEM0_SEARCH_THRESHOLD", "0.1")),
            enable_rerank=os.getenv("MEM0_ENABLE_RERANK", "true").lower() == "true",
            enable_graph=os.getenv("MEM0_ENABLE_GRAPH", "false").lower() == "true",
            app_id=os.getenv("MEM0_APP_ID", "vodex"),
        )


@dataclass
class AppConfig:
    llm: LLMConfig = field(default_factory=LLMConfig)
    mem0: Mem0Config = field(default_factory=Mem0Config)
    enable_memory: bool = True
    enable_memory_storage: bool = True
    max_memory_tokens: int = 500
    prompts_dir: str = "prompts"
    prompts_csv: str = "prompts.csv"

    @classmethod
    def from_env(cls) -> "AppConfig":
        return cls(
            llm=LLMConfig.from_env(),
            mem0=Mem0Config.from_env(),
            enable_memory=os.getenv("ENABLE_MEMORY", "true").lower() == "true",
            enable_memory_storage=os.getenv("ENABLE_MEMORY_STORAGE", "true").lower() == "true",
            max_memory_tokens=int(os.getenv("MAX_MEMORY_TOKENS", "500")),
            prompts_dir=os.getenv("PROMPTS_DIR", "prompts"),
            prompts_csv=os.getenv("PROMPTS_CSV", "prompts.csv"),
        )
