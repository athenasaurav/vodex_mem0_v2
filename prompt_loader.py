"""
Vodex Mem0 MVP v2 — Prompt Loader
=====================================
Loads prompts from:
  - prompts.csv  → registry with metadata (prompt_id, company, type, language, agent, description)
  - prompts/{prompt_id}.txt → the actual system prompt text

Auto-detects {variable} placeholders from the .txt files.
Fully generic: any new prompt type, language, or variable set works without code changes.
"""

import csv
import os
import re
import logging
from typing import Dict, List, Optional

from models import PromptRecord

logger = logging.getLogger(__name__)

# Variables that are NOT real template variables (common in markdown/code)
FALSE_POSITIVE_VARS = {
    "role", "content", "string", "type", "name", "value", "key",
    "object", "array", "number", "boolean", "null", "true", "false",
    "input", "output", "data", "error", "message", "status", "code",
}


class PromptLoader:
    """
    Loads and manages prompt templates from CSV + .txt files.
    
    Directory layout:
        project_root/
        ├── prompts.csv
        └── prompts/
            ├── tamara_bp_ar_001.txt
            ├── tabby_180dpd_en_001.txt
            └── ... (any number of .txt files)
    """

    def __init__(self, csv_path: str = "prompts.csv", prompts_dir: str = "prompts"):
        self.csv_path = csv_path
        self.prompts_dir = prompts_dir
        self.prompts: Dict[str, PromptRecord] = {}
        self._load()

    def _load(self):
        """Load all prompts from CSV + .txt files."""
        if not os.path.exists(self.csv_path):
            logger.warning("prompts.csv not found at %s", self.csv_path)
            return

        with open(self.csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                pid = row.get("prompt_id", "").strip()
                if not pid:
                    continue

                # Load the .txt file
                txt_path = os.path.join(self.prompts_dir, f"{pid}.txt")
                template_text = ""
                if os.path.exists(txt_path):
                    with open(txt_path, "r", encoding="utf-8") as tf:
                        template_text = tf.read()
                else:
                    logger.warning("Prompt file not found: %s", txt_path)
                    continue

                # Auto-detect variables
                variables = self._detect_variables(template_text)

                record = PromptRecord(
                    prompt_id=pid,
                    company=row.get("company", "").strip(),
                    prompt_type=row.get("prompt_type", "").strip(),
                    language=row.get("language", "").strip(),
                    agent_name=row.get("agent_name", "").strip(),
                    description=row.get("description", "").strip(),
                    variables=variables,
                    template_text=template_text,
                    metadata={k: v for k, v in row.items() if k not in (
                        "prompt_id", "company", "prompt_type", "language",
                        "agent_name", "description"
                    )},
                )
                self.prompts[pid] = record
                logger.info(
                    "Loaded prompt: %s (%s/%s/%s) — %d vars detected: %s",
                    pid, record.company, record.prompt_type, record.language,
                    len(variables), variables,
                )

        logger.info("Total prompts loaded: %d", len(self.prompts))

    def _detect_variables(self, text: str) -> List[str]:
        """
        Auto-detect {variable} placeholders in the template text.
        Filters out false positives (markdown/code patterns).
        """
        raw = re.findall(r'\{(\w+)\}', text)
        seen = set()
        variables = []
        for v in raw:
            if v not in seen and v not in FALSE_POSITIVE_VARS and not v.startswith("_"):
                seen.add(v)
                variables.append(v)
        return variables

    def get(self, prompt_id: str) -> Optional[PromptRecord]:
        return self.prompts.get(prompt_id)

    def list_all(self) -> List[Dict]:
        """Return a list of prompt summaries for UI display."""
        return [
            {
                "prompt_id": p.prompt_id,
                "company": p.company,
                "prompt_type": p.prompt_type,
                "language": p.language,
                "agent_name": p.agent_name,
                "description": p.description,
                "variables": p.variables,
                "template_length": len(p.template_text),
            }
            for p in self.prompts.values()
        ]

    def list_ids(self) -> List[str]:
        return list(self.prompts.keys())

    def reload(self):
        """Hot-reload prompts (useful for the Gradio UI)."""
        self.prompts.clear()
        self._load()
