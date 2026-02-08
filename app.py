"""
Vodex Mem0 MVP v2 — Gradio UI
=================================
Tabs:
  1. Prompt Explorer     — Browse all loaded prompts, see variables, preview rendered text
  2. Chat (With Memory)  — Interactive conversation using Mem0
  3. Chat (No Memory)    — Same conversation without Mem0 (baseline)
  4. A/B Comparison      — Side-by-side single-turn comparison with metrics
  5. Multi-Call Demo      — Simulate multiple calls to same caller, show memory accumulation
  6. Memory Browser       — View/search/delete memories for any caller
  7. Metrics Dashboard    — Aggregated latency, tokens, quality across sessions
  8. Setup & Config       — Configure Mem0 custom instructions, reload prompts
"""

import os
import sys
import json
import time
import logging
import traceback
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import gradio as gr

from config import AppConfig
from agent import VodexAgent
from variable_generator import generate_variables, generate_caller_id
from prompt_loader import PromptLoader

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("gradio_app")

# ---------------------------------------------------------------------------
# Global state
# ---------------------------------------------------------------------------
config = AppConfig.from_env()
agent = VodexAgent(config)

# Session tracking for metrics
metrics_log: List[Dict] = []

# Active sessions for chat tabs
active_sessions: Dict[str, object] = {}


# ===========================================================================
# TAB 1: PROMPT EXPLORER
# ===========================================================================

def get_prompt_list():
    """Return formatted prompt list for dropdown."""
    prompts = agent.list_prompts()
    if not prompts:
        return ["No prompts loaded — check prompts.csv and prompts/ folder"]
    return [f"{p['prompt_id']}  |  {p['company']}  |  {p['prompt_type']}  |  {p['language']}" for p in prompts]


def get_prompt_ids():
    return agent.list_prompt_ids()


def explore_prompt(selection: str):
    """Show full details of a selected prompt."""
    if not selection or "No prompts" in selection:
        return "Select a prompt from the dropdown.", "", ""
    pid = selection.split("|")[0].strip()
    info = agent.get_prompt_info(pid)
    if not info:
        return f"Prompt {pid} not found.", "", ""

    # Info panel
    info_md = f"""### {info['prompt_id']}
| Field | Value |
|-------|-------|
| **Company** | {info['company']} |
| **Type** | {info['prompt_type']} |
| **Language** | {info['language']} |
| **Agent** | {info['agent_name']} |
| **Description** | {info['description']} |
| **Template Length** | {info['template_length']:,} chars |
| **Variables Detected** | {len(info['variables'])} |

**Variables:** `{', '.join(info['variables']) if info['variables'] else 'None detected'}`
"""

    # Generate sample variables
    record = agent.prompt_loader.get(pid)
    sample_vars = generate_variables(record.variables, record.language) if record else {}
    vars_json = json.dumps(sample_vars, indent=2, ensure_ascii=False)

    # Rendered preview (first 3000 chars)
    rendered = agent._render(record.template_text, sample_vars) if record else ""
    preview = rendered[:3000]
    if len(rendered) > 3000:
        preview += f"\n\n... [{len(rendered) - 3000:,} more characters]"

    return info_md, vars_json, preview


# ===========================================================================
# TAB 2 & 3: CHAT (WITH / WITHOUT MEMORY)
# ===========================================================================

def start_chat_session(prompt_selection: str, caller_id: str, use_memory: bool):
    """Initialize a chat session."""
    if not prompt_selection or "No prompts" in prompt_selection:
        return "Select a prompt first.", [], ""
    pid = prompt_selection.split("|")[0].strip()
    cid = caller_id.strip() if caller_id.strip() else generate_caller_id()

    try:
        session = agent.start_call(pid, caller_id=cid, use_memory=use_memory)
        key = f"{'mem' if use_memory else 'nomem'}_{session.session_id}"
        active_sessions[key] = session

        vars_display = json.dumps(session.caller_variables, indent=2, ensure_ascii=False)
        memory_display = session.memory_context if session.memory_context else "(No memories found for this caller)"

        status = f"""**Session Started**
- Session ID: `{session.session_id}`
- Prompt: `{pid}`
- Caller: `{cid}`
- Agent ID: `{session.agent_id}`
- Memory: {'ENABLED — ' + str(len(session.memory_context)) + ' chars injected' if session.memory_context else 'No memories found' if use_memory else 'DISABLED'}

**Generated Variables:**
```json
{vars_display}
```

**Memory Context:**
{memory_display}
"""
        return status, [], key
    except Exception as e:
        return f"Error: {e}\n{traceback.format_exc()}", [], ""


def chat_turn(session_key: str, user_message: str, chat_history: list, use_memory: bool, model: str):
    """Process one conversation turn."""
    if not session_key or session_key not in active_sessions:
        chat_history = chat_history or []
        chat_history.append({"role": "user", "content": user_message})
        chat_history.append({"role": "assistant", "content": "⚠️ No active session. Click 'Start Session' first."})
        return chat_history, ""

    session = active_sessions[session_key]
    try:
        mdl = model.strip() if model.strip() else None
        result = agent.process_turn(session, user_message, model=mdl, store_memory=use_memory)

        chat_history = chat_history or []
        chat_history.append({"role": "user", "content": user_message})

        # Build assistant message with metrics
        metrics_line = f"\n\n`⏱ {result['latency_ms']}ms | 📊 {result['usage']['total_tokens']} tokens ({result['usage']['prompt_tokens']}p + {result['usage']['completion_tokens']}c) | 🔄 Turn {result['turn_number']}`"
        chat_history.append({"role": "assistant", "content": result["content"] + metrics_line})

        # Log metrics
        metrics_log.append({
            "timestamp": datetime.now().isoformat(),
            "session_id": session.session_id,
            "prompt_id": session.prompt_record.prompt_id if session.prompt_record else "",
            "turn": result["turn_number"],
            "use_memory": use_memory,
            "latency_ms": result["latency_ms"],
            "total_latency_ms": result["total_latency_ms"],
            "prompt_tokens": result["usage"]["prompt_tokens"],
            "completion_tokens": result["usage"]["completion_tokens"],
            "total_tokens": result["usage"]["total_tokens"],
            "model": result.get("model", ""),
        })

        return chat_history, ""
    except Exception as e:
        chat_history = chat_history or []
        chat_history.append({"role": "user", "content": user_message})
        chat_history.append({"role": "assistant", "content": f"Error: {e}"})
        return chat_history, ""


def end_chat_session(session_key: str, outcome: str, use_memory: bool):
    """End a chat session."""
    if not session_key or session_key not in active_sessions:
        return "No active session."
    session = active_sessions[session_key]
    result = agent.end_call(session, outcome or "completed")
    del active_sessions[session_key]
    return f"""**Session Ended**
- Outcome: `{result['outcome']}`
- Total Turns: {result['total_turns']}
- Had Memory: {result['had_memory']}
- Session: `{result['session_id']}`"""


# ===========================================================================
# TAB 4: A/B COMPARISON
# ===========================================================================

def run_comparison(prompt_selection: str, user_message: str, caller_id: str, model: str):
    """Run side-by-side comparison WITH vs WITHOUT memory."""
    if not prompt_selection or "No prompts" in prompt_selection:
        return "Select a prompt.", "", "", ""
    if not user_message.strip():
        return "Enter a message.", "", "", ""

    pid = prompt_selection.split("|")[0].strip()
    cid = caller_id.strip() if caller_id.strip() else generate_caller_id()
    mdl = model.strip() if model.strip() else None

    try:
        result = agent.compare_with_without_memory(
            prompt_id=pid,
            user_message=user_message,
            caller_id=cid,
            model=mdl,
        )

        wm = result["with_memory"]
        wom = result["without_memory"]
        delta = result["delta"]

        # Response panels
        with_panel = f"""### Response (WITH Memory)
{wm['response']}

---
**Memory Context Injected:**
{wm['memory_context'] if wm['memory_context'] else '(No memories found for this caller)'}"""

        without_panel = f"""### Response (WITHOUT Memory)
{wom['response']}"""

        # Metrics comparison
        metrics_md = f"""### Metrics Comparison

| Metric | With Memory | Without Memory | Difference |
|--------|------------|----------------|------------|
| **LLM Latency** | {wm['latency_ms']}ms | {wom['latency_ms']}ms | {delta['latency_diff_ms']:+.1f}ms |
| **Total Latency** | {wm['total_latency_ms']}ms | {wom['total_latency_ms']}ms | {wm['total_latency_ms'] - wom['total_latency_ms']:+.1f}ms |
| **Prompt Tokens** | {wm['prompt_tokens']} | {wom['prompt_tokens']} | {wm['prompt_tokens'] - wom['prompt_tokens']:+d} |
| **Completion Tokens** | {wm['completion_tokens']} | {wom['completion_tokens']} | {wm['completion_tokens'] - wom['completion_tokens']:+d} |
| **Total Tokens** | {wm['total_tokens']} | {wom['total_tokens']} | {delta['token_diff']:+d} |
| **System Prompt Length** | {wm['system_prompt_length']:,} chars | {wom['system_prompt_length']:,} chars | {wm['system_prompt_length'] - wom['system_prompt_length']:+,d} chars |

**Note:** The "With Memory" call includes Mem0 search latency (~50-200ms) on top of LLM latency. The memory context adds tokens but enables personalized, context-aware responses.
"""

        # Log both
        for label, data, mem in [("with_memory", wm, True), ("without_memory", wom, False)]:
            metrics_log.append({
                "timestamp": datetime.now().isoformat(),
                "session_id": f"comparison_{cid}",
                "prompt_id": pid,
                "turn": 1,
                "use_memory": mem,
                "latency_ms": data["latency_ms"],
                "total_latency_ms": data["total_latency_ms"],
                "prompt_tokens": data["prompt_tokens"],
                "completion_tokens": data["completion_tokens"],
                "total_tokens": data["total_tokens"],
                "model": "",
            })

        return with_panel, without_panel, metrics_md, f"Caller: {cid}"

    except Exception as e:
        err = f"Error: {e}\n{traceback.format_exc()}"
        return err, err, err, ""


# ===========================================================================
# TAB 5: MULTI-CALL DEMO
# ===========================================================================

def run_multi_call_demo(prompt_selection: str, caller_id: str, num_calls: int, model: str):
    """Simulate multiple calls to the same caller, showing memory accumulation."""
    if not prompt_selection or "No prompts" in prompt_selection:
        return "Select a prompt."
    pid = prompt_selection.split("|")[0].strip()
    cid = caller_id.strip() if caller_id.strip() else generate_caller_id()
    mdl = model.strip() if model.strip() else None
    num_calls = int(num_calls)

    # Simulated customer messages for each call
    customer_messages_pool = [
        ["هلا", "ما عندي فلوس الحين", "إن شاء الله نهاية الشهر"],
        ["مرحبا", "أنا أعرف عن المبلغ بس ظروفي صعبة", "خلاص بحاول أسدد"],
        ["Hello", "I already told you I can't pay right now", "Maybe next month"],
        ["السلام عليكم", "إيه أنا أعرف", "طيب بسدد يوم الخميس"],
        ["Hi", "What's this about?", "I'll check and call back"],
        ["هلا والله", "والله ما قصرت بس الراتب ما نزل", "أوكي بسدد أول ما ينزل"],
        ["Yes speaking", "I know about it", "Fine, I'll pay by Friday"],
    ]

    output_parts = []
    output_parts.append(f"## Multi-Call Demo: {num_calls} calls to caller `{cid}`\n")
    output_parts.append(f"**Prompt:** `{pid}`\n\n---\n")

    for call_num in range(1, num_calls + 1):
        output_parts.append(f"\n### 📞 Call {call_num}\n")

        try:
            session = agent.start_call(pid, caller_id=cid, use_memory=True)

            if session.memory_context:
                output_parts.append(f"**Memory Injected ({len(session.memory_context)} chars):**\n```\n{session.memory_context}\n```\n")
            else:
                output_parts.append("**Memory:** (none — first contact)\n")

            messages = customer_messages_pool[(call_num - 1) % len(customer_messages_pool)]
            for msg in messages:
                result = agent.process_turn(session, msg, model=mdl, store_memory=True)
                output_parts.append(f"**Customer:** {msg}")
                output_parts.append(f"**Agent:** {result['content']}")
                output_parts.append(f"`⏱ {result['latency_ms']}ms | 📊 {result['usage']['total_tokens']} tokens`\n")

            outcomes = ["ptp_secured", "callback_requested", "refused", "ptp_secured"]
            outcome = outcomes[(call_num - 1) % len(outcomes)]
            agent.end_call(session, outcome)
            output_parts.append(f"**Call Outcome:** `{outcome}`\n")
            output_parts.append("---")

        except Exception as e:
            output_parts.append(f"**Error in call {call_num}:** {e}\n")

    # Show final memory state
    if agent.mem0:
        memories = agent.mem0.get_all_memories(cid)
        output_parts.append(f"\n### 🧠 Final Memory State ({len(memories)} memories)\n")
        for m in memories:
            output_parts.append(f"- {m.memory_text}")

    return "\n".join(output_parts)


# ===========================================================================
# TAB 6: MEMORY BROWSER
# ===========================================================================

def browse_memories(caller_id: str):
    """View all memories for a caller."""
    if not caller_id.strip():
        return "Enter a caller ID."
    if not agent.mem0:
        return "Mem0 is not enabled. Set MEM0_API_KEY."

    memories = agent.mem0.get_all_memories(caller_id.strip())
    if not memories:
        return f"No memories found for `{caller_id.strip()}`."

    lines = [f"## Memories for `{caller_id.strip()}` ({len(memories)} total)\n"]
    for i, m in enumerate(memories, 1):
        lines.append(f"**{i}.** {m.memory_text}")
        meta_parts = []
        if m.score:
            meta_parts.append(f"score={m.score:.2f}")
        if m.created_at:
            meta_parts.append(f"created={m.created_at}")
        if m.metadata:
            meta_parts.append(f"meta={json.dumps(m.metadata, ensure_ascii=False)}")
        if meta_parts:
            lines.append(f"   `{' | '.join(meta_parts)}`\n")
    return "\n".join(lines)


def search_memories(caller_id: str, query: str):
    """Search memories with a specific query."""
    if not caller_id.strip() or not query.strip():
        return "Enter both caller ID and search query."
    if not agent.mem0:
        return "Mem0 is not enabled."

    results = agent.mem0.search_memories(caller_id.strip(), query.strip())
    if not results:
        return f"No results for query: `{query}`"

    lines = [f"## Search Results for `{query}` (caller: {caller_id.strip()})\n"]
    for i, m in enumerate(results, 1):
        lines.append(f"**{i}.** (score: {m.score:.3f}) {m.memory_text}")
    return "\n".join(lines)


def delete_memories(caller_id: str):
    """Delete all memories for a caller."""
    if not caller_id.strip():
        return "Enter a caller ID."
    if not agent.mem0:
        return "Mem0 is not enabled."

    ok = agent.mem0.delete_user_memories(caller_id.strip())
    return f"Deleted all memories for `{caller_id.strip()}`." if ok else "Delete failed."


# ===========================================================================
# TAB 7: METRICS DASHBOARD
# ===========================================================================

def get_metrics_summary():
    """Aggregate metrics from all sessions."""
    if not metrics_log:
        return "No metrics recorded yet. Run some conversations first."

    with_mem = [m for m in metrics_log if m["use_memory"]]
    without_mem = [m for m in metrics_log if not m["use_memory"]]

    def avg(lst, key):
        vals = [m[key] for m in lst if m.get(key)]
        return round(sum(vals) / len(vals), 1) if vals else 0

    def total(lst, key):
        return sum(m.get(key, 0) for m in lst)

    lines = [f"## Metrics Dashboard ({len(metrics_log)} total data points)\n"]
    lines.append(f"**Recorded:** {metrics_log[0]['timestamp']} → {metrics_log[-1]['timestamp']}\n")

    lines.append("### Averages\n")
    lines.append("| Metric | With Memory | Without Memory |")
    lines.append("|--------|------------|----------------|")
    lines.append(f"| **Avg LLM Latency** | {avg(with_mem, 'latency_ms')}ms | {avg(without_mem, 'latency_ms')}ms |")
    lines.append(f"| **Avg Total Latency** | {avg(with_mem, 'total_latency_ms')}ms | {avg(without_mem, 'total_latency_ms')}ms |")
    lines.append(f"| **Avg Prompt Tokens** | {avg(with_mem, 'prompt_tokens')} | {avg(without_mem, 'prompt_tokens')} |")
    lines.append(f"| **Avg Completion Tokens** | {avg(with_mem, 'completion_tokens')} | {avg(without_mem, 'completion_tokens')} |")
    lines.append(f"| **Avg Total Tokens** | {avg(with_mem, 'total_tokens')} | {avg(without_mem, 'total_tokens')} |")
    lines.append(f"| **Data Points** | {len(with_mem)} | {len(without_mem)} |")

    lines.append("\n### Totals\n")
    lines.append("| Metric | With Memory | Without Memory | Combined |")
    lines.append("|--------|------------|----------------|----------|")
    lines.append(f"| **Total Tokens Used** | {total(with_mem, 'total_tokens'):,} | {total(without_mem, 'total_tokens'):,} | {total(metrics_log, 'total_tokens'):,} |")
    lines.append(f"| **Total Turns** | {len(with_mem)} | {len(without_mem)} | {len(metrics_log)} |")

    # Per-prompt breakdown
    prompts_seen = set(m.get("prompt_id", "") for m in metrics_log)
    if len(prompts_seen) > 1:
        lines.append("\n### Per-Prompt Breakdown\n")
        lines.append("| Prompt ID | Turns | Avg Latency | Avg Tokens |")
        lines.append("|-----------|-------|-------------|------------|")
        for pid in sorted(prompts_seen):
            pm = [m for m in metrics_log if m.get("prompt_id") == pid]
            lines.append(f"| `{pid}` | {len(pm)} | {avg(pm, 'latency_ms')}ms | {avg(pm, 'total_tokens')} |")

    # Raw log (last 20)
    lines.append("\n### Recent Log (last 20 entries)\n")
    lines.append("| Time | Prompt | Turn | Memory | Latency | Tokens |")
    lines.append("|------|--------|------|--------|---------|--------|")
    for m in metrics_log[-20:]:
        ts = m["timestamp"].split("T")[1][:8]
        lines.append(f"| {ts} | `{m.get('prompt_id', '')[:20]}` | {m.get('turn', '')} | {'✅' if m['use_memory'] else '❌'} | {m.get('latency_ms', '')}ms | {m.get('total_tokens', '')} |")

    return "\n".join(lines)


def export_metrics():
    """Export metrics as JSON."""
    if not metrics_log:
        return "No metrics to export."
    path = os.path.join(os.path.dirname(__file__), "metrics_export.json")
    with open(path, "w") as f:
        json.dump(metrics_log, f, indent=2, ensure_ascii=False)
    return f"Exported {len(metrics_log)} entries to `metrics_export.json`"


def clear_metrics():
    """Clear all metrics."""
    metrics_log.clear()
    return "Metrics cleared."


# ===========================================================================
# TAB 8: SETUP & CONFIG
# ===========================================================================

def get_config_display():
    """Show current configuration."""
    mem0_status = "CONNECTED" if agent.mem0 else "NOT CONNECTED"
    mem0_key = config.mem0.api_key[:8] + "..." if config.mem0.api_key else "NOT SET"

    return f"""### Current Configuration

| Setting | Value |
|---------|-------|
| **LLM Model** | `{config.llm.model}` |
| **LLM Base URL** | `{config.llm.base_url}` |
| **LLM Temperature** | {config.llm.temperature} |
| **LLM Max Tokens** | {config.llm.max_tokens} |
| **Mem0 Status** | **{mem0_status}** |
| **Mem0 API Key** | `{mem0_key}` |
| **Mem0 App ID** | `{config.mem0.app_id}` |
| **Mem0 Version** | `{config.mem0.version}` |
| **Mem0 Top-K** | {config.mem0.search_top_k} |
| **Memory Enabled** | {config.enable_memory} |
| **Memory Storage** | {config.enable_memory_storage} |
| **Prompts Dir** | `{config.prompts_dir}` |
| **Prompts CSV** | `{config.prompts_csv}` |
| **Prompts Loaded** | {len(agent.prompt_loader.prompts)} |
"""


def setup_mem0_instructions():
    """Configure Mem0 custom instructions."""
    result = agent.setup_mem0()
    return result


def reload_prompts():
    """Reload prompts from disk."""
    agent.reload_prompts()
    count = len(agent.prompt_loader.prompts)
    return f"Reloaded {count} prompts from disk."


# ===========================================================================
# BUILD THE UI
# ===========================================================================

CUSTOM_THEME = gr.themes.Soft(
    primary_hue="emerald",
    secondary_hue="slate",
    neutral_hue="slate",
)
CUSTOM_CSS = """
.main-header { text-align: center; margin-bottom: 10px; }
.metric-box { background: #1a1a2e; padding: 10px; border-radius: 8px; }
footer { display: none !important; }
"""


def build_ui():
    prompt_choices = get_prompt_list()

    with gr.Blocks(title="Vodex Mem0 MVP") as demo:

        gr.Markdown("""
# Vodex × Mem0 — Voice AI Memory MVP
### Explore, test, and compare AI agent conversations with and without persistent memory
        """, elem_classes=["main-header"])

        # ===== TAB 1: PROMPT EXPLORER =====
        with gr.Tab("📋 Prompt Explorer"):
            gr.Markdown("Browse all loaded prompts, see auto-detected variables, and preview rendered output.")
            with gr.Row():
                prompt_dropdown_explore = gr.Dropdown(
                    choices=prompt_choices, label="Select Prompt", scale=3
                )
                explore_btn = gr.Button("🔍 Explore", variant="primary", scale=1)
            with gr.Row():
                with gr.Column(scale=1):
                    prompt_info = gr.Markdown(label="Prompt Info")
                    prompt_vars = gr.Code(label="Generated Variables (JSON)", language="json")
                with gr.Column(scale=2):
                    prompt_preview = gr.Textbox(label="Rendered Preview (first 3000 chars)", lines=25, max_lines=40)
            explore_btn.click(explore_prompt, [prompt_dropdown_explore], [prompt_info, prompt_vars, prompt_preview])

        # ===== TAB 2: CHAT WITH MEMORY =====
        with gr.Tab("💬 Chat (With Memory)"):
            gr.Markdown("Interactive conversation **with Mem0 memory** enabled. Memories are searched before the call and stored after each turn.")
            with gr.Row():
                prompt_dd_mem = gr.Dropdown(choices=prompt_choices, label="Prompt", scale=2)
                caller_id_mem = gr.Textbox(label="Caller ID (blank = random)", placeholder="+966512345678", scale=1)
                model_mem = gr.Textbox(label="Model (blank = default)", placeholder="gpt-4.1-mini", scale=1)
                start_btn_mem = gr.Button("▶️ Start Session", variant="primary", scale=1)
            session_status_mem = gr.Markdown("Click 'Start Session' to begin.")
            session_key_mem = gr.State("")
            chatbot_mem = gr.Chatbot(label="Conversation (With Memory)", height=400)
            with gr.Row():
                msg_input_mem = gr.Textbox(label="Your message (as the customer)", placeholder="Type customer response...", scale=4)
                send_btn_mem = gr.Button("📤 Send", variant="primary", scale=1)
            with gr.Row():
                outcome_mem = gr.Dropdown(
                    choices=["ptp_secured", "refused", "callback_requested", "already_paid", "dispute", "hostile", "completed"],
                    value="completed", label="Call Outcome", scale=2
                )
                end_btn_mem = gr.Button("🔴 End Call", variant="stop", scale=1)
            end_status_mem = gr.Markdown("")

            start_btn_mem.click(
                lambda p, c: start_chat_session(p, c, True),
                [prompt_dd_mem, caller_id_mem],
                [session_status_mem, chatbot_mem, session_key_mem]
            )
            send_btn_mem.click(
                lambda sk, msg, hist, mdl: chat_turn(sk, msg, hist, True, mdl),
                [session_key_mem, msg_input_mem, chatbot_mem, model_mem],
                [chatbot_mem, msg_input_mem]
            )
            msg_input_mem.submit(
                lambda sk, msg, hist, mdl: chat_turn(sk, msg, hist, True, mdl),
                [session_key_mem, msg_input_mem, chatbot_mem, model_mem],
                [chatbot_mem, msg_input_mem]
            )
            end_btn_mem.click(
                lambda sk, o: end_chat_session(sk, o, True),
                [session_key_mem, outcome_mem],
                [end_status_mem]
            )

        # ===== TAB 3: CHAT WITHOUT MEMORY =====
        with gr.Tab("💬 Chat (No Memory)"):
            gr.Markdown("Baseline conversation **without Mem0**. Same prompts, same LLM, but no memory search or storage.")
            with gr.Row():
                prompt_dd_nomem = gr.Dropdown(choices=prompt_choices, label="Prompt", scale=2)
                caller_id_nomem = gr.Textbox(label="Caller ID (blank = random)", scale=1)
                model_nomem = gr.Textbox(label="Model (blank = default)", placeholder="gpt-4.1-mini", scale=1)
                start_btn_nomem = gr.Button("▶️ Start Session", variant="primary", scale=1)
            session_status_nomem = gr.Markdown("Click 'Start Session' to begin.")
            session_key_nomem = gr.State("")
            chatbot_nomem = gr.Chatbot(label="Conversation (No Memory)", height=400)
            with gr.Row():
                msg_input_nomem = gr.Textbox(label="Your message", placeholder="Type customer response...", scale=4)
                send_btn_nomem = gr.Button("📤 Send", variant="primary", scale=1)
            with gr.Row():
                outcome_nomem = gr.Dropdown(
                    choices=["ptp_secured", "refused", "callback_requested", "already_paid", "dispute", "hostile", "completed"],
                    value="completed", label="Call Outcome", scale=2
                )
                end_btn_nomem = gr.Button("🔴 End Call", variant="stop", scale=1)
            end_status_nomem = gr.Markdown("")

            start_btn_nomem.click(
                lambda p, c: start_chat_session(p, c, False),
                [prompt_dd_nomem, caller_id_nomem],
                [session_status_nomem, chatbot_nomem, session_key_nomem]
            )
            send_btn_nomem.click(
                lambda sk, msg, hist, mdl: chat_turn(sk, msg, hist, False, mdl),
                [session_key_nomem, msg_input_nomem, chatbot_nomem, model_nomem],
                [chatbot_nomem, msg_input_nomem]
            )
            msg_input_nomem.submit(
                lambda sk, msg, hist, mdl: chat_turn(sk, msg, hist, False, mdl),
                [session_key_nomem, msg_input_nomem, chatbot_nomem, model_nomem],
                [chatbot_nomem, msg_input_nomem]
            )
            end_btn_nomem.click(
                lambda sk, o: end_chat_session(sk, o, False),
                [session_key_nomem, outcome_nomem],
                [end_status_nomem]
            )

        # ===== TAB 4: A/B COMPARISON =====
        with gr.Tab("⚖️ A/B Comparison"):
            gr.Markdown("Send the **same message** to the **same prompt** and see side-by-side results WITH vs WITHOUT memory. Measures latency, tokens, and response quality.")
            with gr.Row():
                prompt_dd_ab = gr.Dropdown(choices=prompt_choices, label="Prompt", scale=2)
                caller_id_ab = gr.Textbox(label="Caller ID", placeholder="Use same ID across tests to build memory", scale=1)
                model_ab = gr.Textbox(label="Model", placeholder="gpt-4.1-mini", scale=1)
            msg_ab = gr.Textbox(label="Customer Message", placeholder="e.g., هلا، ما عندي فلوس الحين", lines=2)
            compare_btn = gr.Button("⚡ Run Comparison", variant="primary", size="lg")
            caller_info_ab = gr.Markdown("")
            with gr.Row():
                with gr.Column():
                    result_with = gr.Markdown(label="With Memory")
                with gr.Column():
                    result_without = gr.Markdown(label="Without Memory")
            metrics_ab = gr.Markdown(label="Metrics")

            compare_btn.click(
                run_comparison,
                [prompt_dd_ab, msg_ab, caller_id_ab, model_ab],
                [result_with, result_without, metrics_ab, caller_info_ab]
            )

        # ===== TAB 5: MULTI-CALL DEMO =====
        with gr.Tab("📞 Multi-Call Demo"):
            gr.Markdown("Simulate **multiple calls** to the same caller. Watch how memory accumulates across calls and changes the agent's behavior.")
            with gr.Row():
                prompt_dd_multi = gr.Dropdown(choices=prompt_choices, label="Prompt", scale=2)
                caller_id_multi = gr.Textbox(label="Caller ID (blank = random)", scale=1)
                num_calls = gr.Slider(minimum=2, maximum=5, value=3, step=1, label="Number of Calls", scale=1)
                model_multi = gr.Textbox(label="Model", placeholder="gpt-4.1-mini", scale=1)
            run_multi_btn = gr.Button("🚀 Run Multi-Call Demo", variant="primary", size="lg")
            multi_output = gr.Markdown(label="Demo Output")

            run_multi_btn.click(
                run_multi_call_demo,
                [prompt_dd_multi, caller_id_multi, num_calls, model_multi],
                [multi_output]
            )

        # ===== TAB 6: MEMORY BROWSER =====
        with gr.Tab("🧠 Memory Browser"):
            gr.Markdown("View, search, and manage memories stored in Mem0.")
            with gr.Row():
                caller_id_browse = gr.Textbox(label="Caller ID", placeholder="+966512345678", scale=3)
                browse_btn = gr.Button("📖 View All", variant="primary", scale=1)
            browse_output = gr.Markdown("")
            browse_btn.click(browse_memories, [caller_id_browse], [browse_output])

            gr.Markdown("---")
            with gr.Row():
                search_query = gr.Textbox(label="Search Query", placeholder="payment promises", scale=3)
                search_btn = gr.Button("🔍 Search", variant="secondary", scale=1)
            search_output = gr.Markdown("")
            search_btn.click(search_memories, [caller_id_browse, search_query], [search_output])

            gr.Markdown("---")
            with gr.Row():
                delete_btn = gr.Button("🗑️ Delete All Memories for Caller", variant="stop")
            delete_output = gr.Markdown("")
            delete_btn.click(delete_memories, [caller_id_browse], [delete_output])

        # ===== TAB 7: METRICS =====
        with gr.Tab("📊 Metrics Dashboard"):
            gr.Markdown("Aggregated performance metrics across all sessions.")
            refresh_metrics_btn = gr.Button("🔄 Refresh Metrics", variant="primary")
            metrics_display = gr.Markdown("")
            refresh_metrics_btn.click(get_metrics_summary, [], [metrics_display])
            with gr.Row():
                export_btn = gr.Button("💾 Export JSON")
                clear_btn = gr.Button("🗑️ Clear Metrics", variant="stop")
            export_output = gr.Markdown("")
            export_btn.click(export_metrics, [], [export_output])
            clear_btn.click(clear_metrics, [], [export_output])

        # ===== TAB 8: SETUP =====
        with gr.Tab("⚙️ Setup & Config"):
            config_display = gr.Markdown(get_config_display())
            with gr.Row():
                setup_btn = gr.Button("🔧 Configure Mem0 Custom Instructions", variant="primary")
                reload_btn = gr.Button("🔄 Reload Prompts from Disk", variant="secondary")
            setup_output = gr.Markdown("")
            setup_btn.click(setup_mem0_instructions, [], [setup_output])
            reload_btn.click(reload_prompts, [], [setup_output])
            reload_btn.click(lambda: get_config_display(), [], [config_display])

    return demo


# ===========================================================================
# MAIN
# ===========================================================================

if __name__ == "__main__":
    demo = build_ui()
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
        theme=CUSTOM_THEME,
        css=CUSTOM_CSS,
    )
