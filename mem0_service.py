"""
Vodex Mem0 MVP v2 — Mem0 Service
====================================
Wrapper around Mem0 Cloud Platform API.
Handles search, storage, formatting. Graceful degradation if Mem0 is down.
"""

import logging
import time
from typing import Dict, List, Optional

from mem0 import MemoryClient

from config import AppConfig
from models import CallSession, MemorySearchResult

logger = logging.getLogger(__name__)


class Mem0Service:

    def __init__(self, config: AppConfig):
        self.config = config
        self.mem0_config = config.mem0
        init_kwargs = {"api_key": self.mem0_config.api_key}
        if self.mem0_config.org_id:
            init_kwargs["org_id"] = self.mem0_config.org_id
        if self.mem0_config.project_id:
            init_kwargs["project_id"] = self.mem0_config.project_id
        self.client = MemoryClient(**init_kwargs)
        logger.info("Mem0 client initialized (app_id=%s)", self.mem0_config.app_id)

    # ------------------------------------------------------------------
    # SEARCH
    # ------------------------------------------------------------------

    def search_memories(
        self,
        user_id: str,
        query: str = "What do I know about this person from previous interactions?",
        top_k: Optional[int] = None,
    ) -> List[MemorySearchResult]:
        top_k = top_k or self.mem0_config.search_top_k
        try:
            start = time.time()
            results = self.client.search(
                query=query,
                user_id=user_id,
                top_k=top_k,
                version=self.mem0_config.version,
            )
            ms = (time.time() - start) * 1000
            parsed = self._parse_results(results)
            logger.info("Memory search: user=%s, found=%d, %.0fms", user_id, len(parsed), ms)
            return parsed
        except Exception as e:
            logger.error("Mem0 search failed: %s", e)
            return []

    def get_pre_call_context(self, session: CallSession) -> str:
        query = self._build_query(session)
        memories = self.search_memories(user_id=session.user_id, query=query)
        if not memories:
            return ""
        return self._format_for_injection(memories)

    # ------------------------------------------------------------------
    # STORE
    # ------------------------------------------------------------------

    def store_turn(self, session: CallSession, user_msg: str, assistant_msg: str) -> Optional[Dict]:
        if not self.config.enable_memory_storage:
            return None
        messages = [
            {"role": "user", "content": user_msg},
            {"role": "assistant", "content": assistant_msg},
        ]
        try:
            result = self.client.add(
                messages=messages,
                user_id=session.user_id,
                agent_id=session.agent_id,
                run_id=session.run_id,
                metadata={
                    "company": session.prompt_record.company if session.prompt_record else "",
                    "prompt_type": session.prompt_record.prompt_type if session.prompt_record else "",
                    "language": session.prompt_record.language if session.prompt_record else "",
                    "source": "conversation_turn",
                },
                version=self.mem0_config.version,
            )
            return result
        except Exception as e:
            logger.error("Store turn failed: %s", e)
            return None

    def store_call_summary(self, session: CallSession, outcome: str, summary: str = "") -> Optional[Dict]:
        if not self.config.enable_memory_storage:
            return None
        if not summary:
            summary = self._auto_summary(session, outcome)
        try:
            result = self.client.add(
                messages=[{"role": "assistant", "content": summary}],
                user_id=session.user_id,
                agent_id=session.agent_id,
                run_id=session.run_id,
                metadata={"source": "call_summary", "outcome": outcome},
                version=self.mem0_config.version,
            )
            logger.info("Stored call summary: outcome=%s", outcome)
            return result
        except Exception as e:
            logger.error("Store summary failed: %s", e)
            return None

    # ------------------------------------------------------------------
    # SETUP
    # ------------------------------------------------------------------

    def setup_custom_instructions(self):
        instructions = """
Extract information relevant to debt collection voice calls. Handle both Arabic and English.

Extract:
1. Payment promises (dates, amounts), broken promises, reasons for non-payment
2. Financial difficulties, employment changes, disputes
3. Preferred language, contact time, communication preferences
4. Call outcomes (PTP secured, refused, escalation, third-party)
5. Objection patterns, negotiation tactics, emotional state

Rules:
- Store in the language expressed (Arabic stays Arabic, English stays English)
- One fact per memory, max 2 sentences
- Focus on actionable info for future calls
- Track patterns across calls (e.g., "third broken promise")

Exclude: agent instructions, greeting scripts, technical metadata
"""
        try:
            self.client.project.update(custom_instructions=instructions)
            logger.info("Custom instructions configured")
            return True
        except Exception as e:
            logger.error("Failed to set custom instructions: %s", e)
            return False

    # ------------------------------------------------------------------
    # ADMIN
    # ------------------------------------------------------------------

    def delete_user_memories(self, user_id: str) -> bool:
        try:
            self.client.delete_all(user_id=user_id)
            logger.info("Deleted all memories for user: %s", user_id)
            return True
        except Exception as e:
            logger.error("Delete failed: %s", e)
            return False

    def get_all_memories(self, user_id: str) -> List[MemorySearchResult]:
        try:
            results = self.client.get_all(user_id=user_id, version=self.mem0_config.version)
            return self._parse_results(results)
        except Exception as e:
            logger.error("Get all memories failed: %s", e)
            return []

    # ------------------------------------------------------------------
    # INTERNAL
    # ------------------------------------------------------------------

    def _build_query(self, session: CallSession) -> str:
        if not session.prompt_record:
            return "What do I know about this person from previous interactions?"
        pt = session.prompt_record.prompt_type.lower()
        company = session.prompt_record.company
        queries = {
            "broken_promise": f"Payment promises broken, objection patterns, financial situation. Previous {company} interactions.",
            "ptp_reminder": f"Payment reliability, kept promises, previous {company} interactions.",
            "180dpd": f"Severely overdue caller history, contact attempts, objections, payment behavior.",
            "early_collection": f"Early stage collection history, willingness to pay, communication preferences.",
            "legal_notice": f"Legal escalation history, previous warnings, compliance status.",
        }
        return queries.get(pt, "What do I know about this person from previous interactions?")

    def _format_for_injection(self, memories: List[MemorySearchResult]) -> str:
        seen = set()
        unique = []
        for m in memories:
            if m.memory_text not in seen:
                seen.add(m.memory_text)
                unique.append(m)
        lines = ["--- PREVIOUS INTERACTION CONTEXT / معلومات من تواصلات سابقة ---"]
        for m in unique:
            lines.append(f"- {m.memory_text}")
        lines.append("---")
        lines.append(
            "Use this context to personalize your approach. "
            "Do not tell the customer you have records unless strategically relevant. "
            "استخدم هذه المعلومات لتخصيص أسلوبك."
        )
        return "\n".join(lines)

    def _auto_summary(self, session: CallSession, outcome: str) -> str:
        company = session.prompt_record.company if session.prompt_record else "unknown"
        ptype = session.prompt_record.prompt_type if session.prompt_record else "unknown"
        turns = len([m for m in session.conversation_history if m["role"] == "user"])
        desc_map = {
            "ptp_secured": "Customer made a promise to pay",
            "refused": "Customer refused to commit",
            "callback_requested": "Customer requested callback",
            "already_paid": "Customer claims already paid",
            "dispute": "Customer disputed the charge",
            "hostile": "Customer became hostile",
            "no_answer": "No answer on the call",
        }
        desc = desc_map.get(outcome, f"Outcome: {outcome}")
        return f"Call summary ({company} {ptype}): {desc}. {turns} customer turns."

    def _parse_results(self, raw) -> List[MemorySearchResult]:
        if isinstance(raw, dict):
            items = raw.get("results", raw.get("memories", []))
        elif isinstance(raw, list):
            items = raw
        else:
            return []
        parsed = []
        for item in items:
            try:
                parsed.append(MemorySearchResult(
                    memory_id=item.get("id", ""),
                    memory_text=item.get("memory", ""),
                    score=item.get("score", 0.0),
                    created_at=item.get("created_at", ""),
                    metadata=item.get("metadata", {}),
                ))
            except Exception:
                continue
        return parsed
