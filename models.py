"""
Vodex Mem0 MVP v2 — Data Models
==================================
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from datetime import datetime
import uuid


@dataclass
class PromptRecord:
    """One row from prompts.csv + the loaded .txt content."""
    prompt_id: str
    company: str
    prompt_type: str
    language: str
    agent_name: str
    description: str = ""
    variables: List[str] = field(default_factory=list)  # auto-detected from template
    template_text: str = ""  # loaded from .txt file
    metadata: Dict = field(default_factory=dict)

    @property
    def agent_id(self) -> str:
        return f"{self.company}_{self.prompt_type}_{self.language}"


@dataclass
class CallSession:
    """Active call state — one per concurrent conversation."""
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    prompt_record: Optional[PromptRecord] = None
    caller_variables: Dict[str, str] = field(default_factory=dict)
    conversation_history: List[Dict[str, str]] = field(default_factory=list)
    rendered_system_prompt: str = ""
    memory_context: str = ""
    call_outcome: str = ""
    started_at: datetime = field(default_factory=datetime.now)

    @property
    def run_id(self) -> str:
        return self.session_id

    @property
    def user_id(self) -> str:
        return self.caller_variables.get("caller_id", "unknown")

    @property
    def agent_id(self) -> str:
        return self.prompt_record.agent_id if self.prompt_record else "unknown"

    def add_turn(self, role: str, content: str):
        self.conversation_history.append({"role": role, "content": content})

    def get_openai_messages(self) -> List[Dict[str, str]]:
        system_content = self.rendered_system_prompt
        if self.memory_context:
            system_content += f"\n\n{self.memory_context}"
        messages = [{"role": "system", "content": system_content}]
        messages.extend(self.conversation_history)
        return messages


@dataclass
class MemorySearchResult:
    memory_id: str
    memory_text: str
    score: float = 0.0
    created_at: str = ""
    metadata: Dict = field(default_factory=dict)
