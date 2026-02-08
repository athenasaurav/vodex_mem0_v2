"""
Vodex Mem0 MVP v2 — Agent Orchestrator
==========================================
Ties together: PromptLoader + VariableGenerator + Mem0Service + LLMClient.

Call lifecycle:
    session = agent.start_call(prompt_id, variables_override={})
    result  = agent.process_turn(session, "user message")
    stats   = agent.end_call(session, "ptp_secured")
"""

import re
import logging
import time
from typing import Dict, List, Optional

from config import AppConfig
from models import CallSession, PromptRecord
from prompt_loader import PromptLoader
from variable_generator import generate_variables, generate_caller_id
from mem0_service import Mem0Service
from llm_client import LLMClient

logger = logging.getLogger(__name__)


class VodexAgent:

    def __init__(self, config: AppConfig):
        self.config = config
        self.prompt_loader = PromptLoader(
            csv_path=config.prompts_csv,
            prompts_dir=config.prompts_dir,
        )
        self.llm_client = LLMClient(config.llm)

        self.mem0: Optional[Mem0Service] = None
        if config.enable_memory and config.mem0.api_key:
            try:
                self.mem0 = Mem0Service(config)
                logger.info("Mem0 ENABLED")
            except Exception as e:
                logger.warning("Mem0 init failed, running without memory: %s", e)
        else:
            logger.info("Mem0 DISABLED")

    # ------------------------------------------------------------------
    # CALL LIFECYCLE
    # ------------------------------------------------------------------

    def start_call(
        self,
        prompt_id: str,
        variables_override: Optional[Dict[str, str]] = None,
        caller_id: Optional[str] = None,
        use_memory: bool = True,
    ) -> CallSession:
        """
        Start a new call session.
        
        1. Load prompt from .txt file
        2. Generate random variables (or use overrides)
        3. Render the prompt
        4. Search Mem0 for caller history (if enabled)
        5. Inject memory context
        """
        record = self.prompt_loader.get(prompt_id)
        if not record:
            raise ValueError(f"Prompt not found: {prompt_id}")

        # Generate or use provided variables
        variables = generate_variables(record.variables, record.language)
        if caller_id:
            variables["caller_id"] = caller_id
        if variables_override:
            variables.update(variables_override)

        # Render the prompt
        rendered = self._render(record.template_text, variables)

        session = CallSession(
            prompt_record=record,
            caller_variables=variables,
            rendered_system_prompt=rendered,
        )

        # Search Mem0
        if use_memory and self.mem0 and self.config.enable_memory:
            try:
                start = time.time()
                ctx = self.mem0.get_pre_call_context(session)
                ms = (time.time() - start) * 1000
                if ctx:
                    session.memory_context = ctx
                    logger.info("Memory injected: %d chars, %.0fms", len(ctx), ms)
            except Exception as e:
                logger.warning("Memory search failed: %s", e)

        return session

    def process_turn(
        self,
        session: CallSession,
        user_message: str,
        model: Optional[str] = None,
        store_memory: bool = True,
    ) -> Dict:
        """Process one conversation turn."""
        turn_start = time.time()

        session.add_turn("user", user_message)
        llm_result = self.llm_client.chat_with_session(session, model=model)
        assistant_msg = llm_result["content"]
        session.add_turn("assistant", assistant_msg)

        # Store in Mem0 (non-blocking)
        if store_memory and self.mem0 and self.config.enable_memory_storage:
            try:
                self.mem0.store_turn(session, user_message, assistant_msg)
            except Exception as e:
                logger.warning("Memory store failed: %s", e)

        total_ms = (time.time() - turn_start) * 1000
        return {
            **llm_result,
            "turn_number": len([m for m in session.conversation_history if m["role"] == "user"]),
            "total_latency_ms": round(total_ms, 1),
            "session_id": session.session_id,
        }

    def end_call(self, session: CallSession, outcome: str = "completed") -> Dict:
        """End a call and store summary."""
        session.call_outcome = outcome
        if self.mem0 and self.config.enable_memory_storage:
            try:
                self.mem0.store_call_summary(session, outcome)
            except Exception as e:
                logger.warning("Summary store failed: %s", e)

        user_turns = [m for m in session.conversation_history if m["role"] == "user"]
        return {
            "session_id": session.session_id,
            "prompt_id": session.prompt_record.prompt_id if session.prompt_record else "",
            "caller_id": session.user_id,
            "outcome": outcome,
            "total_turns": len(user_turns),
            "had_memory": bool(session.memory_context),
        }

    # ------------------------------------------------------------------
    # A/B COMPARISON
    # ------------------------------------------------------------------

    def compare_with_without_memory(
        self,
        prompt_id: str,
        user_message: str,
        caller_id: Optional[str] = None,
        variables_override: Optional[Dict[str, str]] = None,
        model: Optional[str] = None,
    ) -> Dict:
        """
        Run the same turn WITH and WITHOUT Mem0 for side-by-side comparison.
        Returns both results with latency, tokens, and memory context.
        """
        cid = caller_id or generate_caller_id()

        # WITH memory
        session_with = self.start_call(prompt_id, variables_override, caller_id=cid, use_memory=True)
        result_with = self.process_turn(session_with, user_message, model=model, store_memory=False)

        # WITHOUT memory
        session_without = self.start_call(prompt_id, variables_override, caller_id=cid, use_memory=False)
        result_without = self.process_turn(session_without, user_message, model=model, store_memory=False)

        return {
            "with_memory": {
                "response": result_with["content"],
                "prompt_tokens": result_with["usage"]["prompt_tokens"],
                "completion_tokens": result_with["usage"]["completion_tokens"],
                "total_tokens": result_with["usage"]["total_tokens"],
                "latency_ms": result_with["latency_ms"],
                "total_latency_ms": result_with["total_latency_ms"],
                "memory_context": session_with.memory_context,
                "system_prompt_length": len(session_with.rendered_system_prompt),
            },
            "without_memory": {
                "response": result_without["content"],
                "prompt_tokens": result_without["usage"]["prompt_tokens"],
                "completion_tokens": result_without["usage"]["completion_tokens"],
                "total_tokens": result_without["usage"]["total_tokens"],
                "latency_ms": result_without["latency_ms"],
                "total_latency_ms": result_without["total_latency_ms"],
                "system_prompt_length": len(session_without.rendered_system_prompt),
            },
            "delta": {
                "token_diff": result_with["usage"]["total_tokens"] - result_without["usage"]["total_tokens"],
                "latency_diff_ms": round(result_with["latency_ms"] - result_without["latency_ms"], 1),
            },
        }

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    def _render(self, template: str, variables: Dict[str, str]) -> str:
        """Substitute {variables} in the template text."""
        rendered = template
        for k, v in variables.items():
            rendered = rendered.replace(f"{{{k}}}", str(v))
        return rendered

    def list_prompts(self) -> List[Dict]:
        return self.prompt_loader.list_all()

    def list_prompt_ids(self) -> List[str]:
        return self.prompt_loader.list_ids()

    def get_prompt_info(self, prompt_id: str) -> Optional[Dict]:
        r = self.prompt_loader.get(prompt_id)
        if not r:
            return None
        return {
            "prompt_id": r.prompt_id,
            "company": r.company,
            "prompt_type": r.prompt_type,
            "language": r.language,
            "agent_name": r.agent_name,
            "description": r.description,
            "variables": r.variables,
            "template_length": len(r.template_text),
            "template_preview": r.template_text[:500] + "..." if len(r.template_text) > 500 else r.template_text,
        }

    def reload_prompts(self):
        self.prompt_loader.reload()

    def setup_mem0(self) -> str:
        if self.mem0:
            ok = self.mem0.setup_custom_instructions()
            return "Custom instructions configured." if ok else "Failed to configure."
        return "Mem0 not enabled."
