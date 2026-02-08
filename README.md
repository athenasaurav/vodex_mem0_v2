# Vodex × Mem0 — Voice AI Memory MVP

A fully functional MVP that integrates **Mem0** (persistent memory layer) with **Vodex-style Voice AI agents** for debt collection. Features a **Gradio UI** with 8 tabs for exploring prompts, chatting with/without memory, running A/B comparisons, simulating multi-call scenarios, browsing memories, and tracking performance metrics.

---

## Table of Contents

1. [Project Structure](#project-structure)
2. [Prerequisites](#prerequisites)
3. [Installation](#installation)
4. [Configuration](#configuration)
5. [Quick Start](#quick-start)
6. [Adding New Prompts](#adding-new-prompts)
7. [Gradio UI Guide](#gradio-ui-guide)
8. [Architecture Overview](#architecture-overview)
9. [API Reference](#api-reference)
10. [Troubleshooting](#troubleshooting)

---

## Project Structure

```
vodex_mem0_v2/
├── app.py                  # Gradio UI (main entry point)
├── agent.py                # Orchestrator: start_call → process_turn → end_call
├── mem0_service.py         # Mem0 Cloud API wrapper
├── llm_client.py           # Model-swappable OpenAI-compatible LLM client
├── prompt_loader.py        # CSV + .txt prompt loading with auto variable detection
├── variable_generator.py   # Random realistic variable generation (Arabic + English)
├── config.py               # All settings from environment variables
├── models.py               # Data models (PromptRecord, CallSession, etc.)
├── prompts.csv             # Prompt registry (one row per prompt)
├── prompts/                # System prompt .txt files
│   ├── tamara_bp_ar_001.txt
│   ├── tabby_180dpd_en_001.txt
│   ├── tamara_reminder_ar_001.txt
│   ├── cleargrid_demo_en_001.txt
│   ├── stc_early_ar_001.txt
│   ├── noon_dispute_en_001.txt
│   ├── tabby_30dpd_ar_001.txt
│   ├── tamara_legal_en_001.txt
│   ├── stc_callback_ar_001.txt
│   └── cleargrid_survey_en_001.txt
├── requirements.txt
├── .env.example
└── README.md               # This file
```

---

## Prerequisites

| Requirement | Details |
|-------------|---------|
| **Python** | 3.10 or higher |
| **OpenAI API Key** | For GPT-4.1-mini or any OpenAI-compatible model |
| **Mem0 API Key** | From [Mem0 Platform](https://app.mem0.ai) (cloud subscription) |
| **OS** | Linux, macOS, or Windows (WSL recommended) |

---

## Installation

### Step 1: Clone or Extract

```bash
# If from ZIP:
unzip vodex_mem0_v2.zip
cd vodex_mem0_v2

# If from Git:
git clone <your-repo-url>
cd vodex_mem0_v2
```

### Step 2: Create Virtual Environment (Recommended)

```bash
python3 -m venv venv
source venv/bin/activate   # Linux/macOS
# venv\Scripts\activate    # Windows
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

This installs:

| Package | Purpose |
|---------|---------|
| `openai` | LLM API client (works with any OpenAI-compatible endpoint) |
| `mem0ai` | Mem0 Cloud Platform SDK |
| `gradio` | Web UI framework |
| `python-dotenv` | Environment variable loading from `.env` file |

### Step 4: Configure Environment

```bash
cp .env.example .env
```

Edit `.env` with your actual keys:

```bash
# REQUIRED
OPENAI_API_KEY=sk-your-actual-openai-key
MEM0_API_KEY=m0-your-actual-mem0-key

# OPTIONAL (defaults shown)
LLM_MODEL=gpt-4.1-mini
LLM_TEMPERATURE=0.7
LLM_MAX_TOKENS=300
```

---

## Configuration

All settings are controlled via environment variables (or `.env` file). Here is the complete reference:

### LLM Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | (required) | Your OpenAI API key |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | API endpoint (change for Azure, local models, etc.) |
| `LLM_MODEL` | `gpt-4.1-mini` | Model name (gpt-4.1-mini, gpt-4.1-nano, gemini-2.5-flash, etc.) |
| `LLM_TEMPERATURE` | `0.7` | Response randomness (0.0 = deterministic, 1.0 = creative) |
| `LLM_MAX_TOKENS` | `300` | Max response length (keep low for voice — 30 words ≈ 50 tokens) |
| `LLM_TIMEOUT` | `10` | API timeout in seconds |

### Mem0 Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `MEM0_API_KEY` | (required for memory) | Your Mem0 Platform API key |
| `MEM0_ORG_ID` | (optional) | Mem0 organization ID |
| `MEM0_PROJECT_ID` | (optional) | Mem0 project ID |
| `MEM0_APP_ID` | `vodex` | App identifier for memory scoping |
| `MEM0_SEARCH_TOP_K` | `5` | Number of memories to retrieve per search |
| `MEM0_SEARCH_THRESHOLD` | `0.1` | Minimum relevance score for memories |
| `MEM0_ENABLE_RERANK` | `true` | Enable Mem0's reranking for better relevance |
| `MEM0_ENABLE_GRAPH` | `false` | Enable graph memory (experimental) |
| `MEM0_VERSION` | `v2` | Mem0 API version |

### Feature Flags

| Variable | Default | Description |
|----------|---------|-------------|
| `ENABLE_MEMORY` | `true` | Master switch for Mem0 integration |
| `ENABLE_MEMORY_STORAGE` | `true` | Whether to store new memories after each turn |
| `MAX_MEMORY_TOKENS` | `500` | Max tokens for injected memory context |

### Prompt Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `PROMPTS_DIR` | `prompts` | Directory containing .txt prompt files |
| `PROMPTS_CSV` | `prompts.csv` | CSV file with prompt registry |

---

## Quick Start

### Launch the Gradio UI

```bash
python3 app.py
```

Open your browser to `http://localhost:7860`. You will see 8 tabs.

### Running Without Mem0 (LLM Only)

If you only have an OpenAI key and no Mem0 key, the app still works. Memory features will be disabled, but you can still explore prompts, chat with the LLM, and measure latency/tokens.

```bash
# Just set OpenAI key, skip Mem0
export OPENAI_API_KEY=sk-your-key
python3 app.py
```

### First-Time Mem0 Setup

When using Mem0 for the first time, go to the **Setup & Config** tab and click **"Configure Mem0 Custom Instructions"**. This sets up bilingual (Arabic/English) fact extraction rules optimized for debt collection.

---

## Adding New Prompts

The system is fully generic. To add a new prompt, you need exactly 2 things:

### Step 1: Create the .txt File

Create a new file in the `prompts/` folder. The filename must match the `prompt_id` in the CSV.

```
prompts/my_new_prompt_001.txt
```

Write your system prompt using `{variable}` placeholders for dynamic values:

```
You are {AgentName}, calling on behalf of {Company}.
Customer: {FirstName} {LastName}
Amount due: {amount}
Due date: {DueDate}

[... rest of your prompt ...]
```

### Step 2: Add a Row to prompts.csv

```csv
prompt_id,company,prompt_type,language,agent_name,description
my_new_prompt_001,acme,early_collection,english,Alex,ACME early stage collection
```

### Step 3: Reload

Either restart the app or click **"Reload Prompts from Disk"** in the Setup tab.

### How Variables Work

The system **auto-detects** all `{variable}` placeholders in your .txt file. It then generates random realistic values based on the variable name pattern:

| Variable Pattern | Generated Value |
|-----------------|-----------------|
| `FirstName`, `first_name` | Random Arabic/English first name |
| `LastName`, `last_name` | Random Arabic/English last name |
| `amount`, `balance`, `total` | Random amount in words |
| `DueDate`, `due_date` | Random past date |
| `PTPDate`, `promise_date` | Random future date |
| `Merchant`, `store` | Random merchant name |
| `phone`, `mobile`, `caller_id` | Random Gulf phone number |
| `reference`, `account`, `id` | Random reference number |
| `email` | Generated email |
| `today` | Current date |
| `time_zone` | Asia/Riyadh |
| Anything else | `[variable_name]` placeholder |

---

## Gradio UI Guide

### Tab 1: Prompt Explorer

Browse all loaded prompts, see auto-detected variables, and preview the rendered prompt with random values filled in. Use this to verify your prompts load correctly.

### Tab 2: Chat (With Memory)

Interactive conversation with **Mem0 enabled**. Before the call starts, Mem0 is searched for any previous interactions with this caller. After each turn, the conversation is stored in Mem0. Use the same Caller ID across multiple sessions to see memory accumulate.

### Tab 3: Chat (No Memory)

Identical to Tab 2 but with **Mem0 disabled**. Use this as a baseline to compare response quality and latency.

### Tab 4: A/B Comparison

Send the **exact same message** with the **exact same prompt** and get side-by-side results. Shows a metrics table comparing latency (ms), prompt tokens, completion tokens, and total tokens between the two modes.

**Tip:** Use the same Caller ID and run multiple comparisons. After a few conversations in Tab 2, the A/B comparison will show how memory changes the agent's response.

### Tab 5: Multi-Call Demo

Simulate 2-5 sequential calls to the same caller. Watch how the agent's behavior changes as memory accumulates:

- **Call 1:** No memory (first contact)
- **Call 2:** Agent knows about Call 1's outcome
- **Call 3:** Agent knows the full history and adapts strategy

### Tab 6: Memory Browser

View all stored memories for any caller ID. Search with specific queries. Delete memories (useful for testing or GDPR compliance).

### Tab 7: Metrics Dashboard

Aggregated performance data across all sessions. Shows average latency, token usage, and per-prompt breakdowns. Export as JSON for further analysis.

### Tab 8: Setup & Config

View current configuration, configure Mem0 custom instructions (first-time setup), and reload prompts from disk without restarting.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                    Gradio UI (app.py)                │
│  [Explorer] [Chat+Mem] [Chat-Mem] [A/B] [Multi]... │
└──────────────────────┬──────────────────────────────┘
                       │
                ┌──────▼──────┐
                │  agent.py   │  ← Orchestrator
                │ start_call  │
                │ process_turn│
                │ end_call    │
                └──┬───┬───┬──┘
                   │   │   │
        ┌──────────┘   │   └──────────┐
        ▼              ▼              ▼
┌──────────────┐ ┌───────────┐ ┌──────────────┐
│prompt_loader │ │mem0_service│ │  llm_client  │
│  .py         │ │  .py       │ │  .py         │
│              │ │            │ │              │
│ CSV + .txt   │ │ Mem0 Cloud │ │ OpenAI API   │
│ Auto-detect  │ │ Search     │ │ Any model    │
│ variables    │ │ Store      │ │ Swappable    │
└──────────────┘ └───────────┘ └──────────────┘
        │              │              │
        ▼              ▼              ▼
   prompts/*.txt   Mem0 Platform   GPT-4.1-mini
   prompts.csv                     (or any LLM)
```

### Call Lifecycle

```
1. start_call(prompt_id, caller_id)
   ├── Load prompt from .txt file
   ├── Generate/use caller variables
   ├── Render prompt (fill {variables})
   └── Search Mem0 for caller history → inject into system prompt

2. process_turn(session, user_message)
   ├── Add user message to conversation
   ├── Send to LLM (system + memory + history)
   ├── Get response + measure latency/tokens
   └── Store turn in Mem0

3. end_call(session, outcome)
   └── Store call summary in Mem0
```

---

## API Reference

### Using as a Python Module

```python
from config import AppConfig
from agent import VodexAgent

config = AppConfig.from_env()
agent = VodexAgent(config)

# Start a call
session = agent.start_call(
    prompt_id="tamara_bp_ar_001",
    caller_id="+966512345678",
)

# Process turns
result = agent.process_turn(session, "هلا")
print(result["content"])       # Agent response
print(result["latency_ms"])    # LLM latency
print(result["usage"])         # Token counts

# End the call
stats = agent.end_call(session, outcome="ptp_secured")
```

### Swapping Models

```python
# Per-turn model override
result = agent.process_turn(session, "hello", model="gpt-4.1-nano")

# Or set globally via environment
# LLM_MODEL=gemini-2.5-flash
# LLM_BASE_URL=https://your-proxy.com/v1
```

### A/B Comparison

```python
comparison = agent.compare_with_without_memory(
    prompt_id="tabby_180dpd_en_001",
    user_message="I can't pay right now",
    caller_id="+971501234567",
)
print(comparison["with_memory"]["response"])
print(comparison["without_memory"]["response"])
print(comparison["delta"]["token_diff"])
```

---

## Troubleshooting

### "Mem0 DISABLED" in logs

This means `MEM0_API_KEY` is not set. The app still works for LLM-only features. Set the key in `.env` to enable memory.

### "Prompt file not found"

The `prompt_id` in `prompts.csv` must exactly match the filename (without `.txt`) in the `prompts/` folder. Check for typos and ensure the file exists.

### "No prompts loaded"

Make sure `prompts.csv` exists in the same directory where you run `python3 app.py`. The path is relative to the working directory.

### Gradio version issues

This project is tested with Gradio 6.x. If you have an older version:

```bash
pip install --upgrade gradio
```

### High latency

Latency depends on your LLM provider. For lower latency, try `gpt-4.1-nano` or a locally hosted model. Mem0 search adds ~50-200ms overhead but saves tokens on subsequent calls.

### Arabic text not rendering

Ensure your terminal and browser support UTF-8. The Gradio UI handles Arabic natively. If using the Python API directly, ensure your console supports RTL text.

---

## License

Internal use only. Not for redistribution.
