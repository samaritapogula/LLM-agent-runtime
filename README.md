# LLM Agent Runtime

[![tests](https://github.com/samaritapogula/LLM-agent-runtime/actions/workflows/tests.yml/badge.svg)](https://github.com/samaritapogula/LLM-agent-runtime/actions/workflows/tests.yml)

A minimal AI agent runtime built from scratch in Python.
No LangChain, no AutoGen, no agent frameworks of any kind.

The agent holds multi-turn conversations, calls Python tools on demand, reads and searches documents, persists sessions to SQLite, and loads new capabilities from JSON files at startup — in about 930 lines of Python, with no agent framework.

---

## Features

| Feature | Details |
|---|---|
| Manual agent loop | LLM → tool → LLM, implemented from scratch |
| Tool calling | OpenAI tool-use protocol via the OpenAI Python SDK |
| Built-in tools | `get_current_time`, `calculate`, `read_file`, `search_document` |
| Document parsing | PDF (pdfplumber), CSV (pandas), Excel (.xlsx / .xls) |
| Smart document search | TF-IDF over chunked text — finds relevant sections in large PDFs |
| Session persistence | SQLite — resume any conversation across restarts |
| Dynamic skills | Drop a `.json` + `.py` file into `skills/` to add a new tool |
| Configurable model | Switch providers and models via `.env` — no code changes needed |
| Rollback on error | Message history restored if any turn fails mid-way |
| History trimming | Context window overflow prevented automatically |
| Duplicate-call guard | Detects and breaks infinite tool loops |
| Rate-limit retries | Exponential backoff on 429 responses |

---

## Architecture

```
User input
    |
    v
main.py (CLI)
    |
    v
agent.py (loop)  <----------+
    |                        |
    v                        |
llm.py (API call)            |
    |                        |
    v                        |
Response: text? -----------> return to user
Response: tool_calls?
    |
    v
tools.py (registry)
    |
    +---> parsers.py           (PDF / CSV / Excel)
    +---> document_search.py   (TF-IDF chunk search)
    +---> skills/*.py          (dynamic tools)
    |
    v
Tool results appended to history
    |
    +-- back to llm.py (loop, up to 6 iterations)
```

### How the loop decides it is done

The agent calls the model and checks the response:

- **Text only:** the model has its answer. Append to history, return to user. Done.
- **Tool calls:** execute each tool, append results, call the model again.
- **Duplicate call detected:** the model is looping. Inject a hint message, call once more with tools disabled, force a plain-text reply.
- **Iteration cap reached (6):** same forced final reply — the user always gets an answer.

---

## File Structure

```
LLM-agent-runtime/
├── main.py              CLI: argument parsing, input loop, session save/load
├── agent.py             Agent class: conversation state, tool-calling loop
├── llm.py               API client, model calls, exponential-backoff retries
├── tools.py             Tool registry, OpenAI schemas, execution dispatch
├── parsers.py           PDF / CSV / Excel text extraction (truncated + full)
├── document_search.py   TF-IDF chunked search for large documents
├── runtime.py           Thread-pool runtime serving many sessions in parallel
├── session.py           SQLite save/load/list for conversation history
├── skill_loader.py      Dynamic tool discovery from skills/*.json + *.py
├── requirements.txt     Python dependencies (version ranges pinned)
├── tests/               pytest suite with a fake model (no API key needed)
├── .env.example         Configuration template
├── sample_files/        Example documents for testing
└── skills/              Drop-in tool definitions
    ├── __init__.py
    ├── random_number.json
    └── random_number.py
```

---

## Installation

```bash
git clone https://github.com/samaritapogula/LLM-agent-runtime
cd LLM-agent-runtime

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env
# Open .env and add your OPENROUTER_API_KEY
```

---

## Configuration

**.env.example**
```
OPENROUTER_API_KEY=your_api_key_here
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openai/gpt-4.1-mini
OPENROUTER_MAX_TOKENS=100
# Optional: folder the agent is allowed to read documents from (default: sample_files/)
# AGENT_FILES_DIR=/path/to/your/documents
```

All four `OPENROUTER_*` values except `MAX_TOKENS` are required; the app stops at startup with a clear message if one is missing.

Get a free API key at https://openrouter.ai.

**Recommended model:** `openai/gpt-4.1-mini` — reliable tool-calling, low cost. Any OpenRouter-compatible model works; switch via `.env` without touching code.

**Token budget:** Keep `OPENROUTER_MAX_TOKENS` at 100 or below for free-tier accounts. The document search system returns at most 4,000 characters per tool call, well within typical context limits.

---

## Usage

```bash
# Basic conversation
python main.py

# Named session — saves after every turn and resumes on restart
python main.py --session my_project

# List all saved sessions
python main.py --list-sessions
```

**In-conversation commands:**

| Command | Effect |
|---|---|
| `reset` | Clear conversation history (session file also updated) |
| `exit` or `quit` | Quit the program |

---

## Example Commands

```
You: What is the current date and time?
You: Calculate (125000 * 1.08) / 12
You: Generate a random number between 1 and 100
You: Read sample_files/finance_data.xlsx and summarise the data
You: What was Apple's total net sales in fiscal 2025? File: sample_files/apple_annual_report.pdf
You: Compare the revenue figures in apple_annual_report.pdf with finance_data.xlsx
```

---

## Session Persistence

Sessions are stored in `sessions.db` (SQLite, created automatically on first run).

```bash
# Start a session
python main.py --session work

# Resume it later — full history is restored
python main.py --session work

# The model remembers everything from the previous run
You: What did I ask you earlier?

# See all saved sessions
python main.py --list-sessions
```

Sessions store the raw message history, including tool calls and their results. The model receives this full history on every turn, enabling true cross-session memory. The `updated_at` column is migrated automatically if you have an older `sessions.db`.

---

## Tool Calling — Design Explained

### What is a tool?

A tool is a Python function paired with a JSON schema that describes its name, purpose, and parameters. The runtime passes all schemas to the model on every call. The model decides when and how to call a tool; the runtime executes it.

**Example — `get_current_time`:**

```python
# Python function
def get_current_time() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# OpenAI schema sent to the model
{
  "type": "function",
  "function": {
    "name": "get_current_time",
    "description": "Return the current local date and time.",
    "parameters": {"type": "object", "properties": {}, "required": []}
  }
}
```

### How are results returned to the model?

After a tool runs, its output is appended to the conversation as a `role: "tool"` message with a `tool_call_id` matching the model's request. The model sees this result in the next iteration and uses it to form its reply.

```
History after one tool iteration:
  [system] [user] [assistant + tool_calls] [tool result] --> [next LLM call]
```

### What happens if a tool fails?

Errors are returned as plain strings (e.g. `"Error: File not found: data.csv"`). The model receives the error message and can explain it to the user — the runtime never crashes on a tool failure.

### Built-in tools

| Tool | When the model uses it |
|---|---|
| `get_current_time` | Any question about the current date or time |
| `calculate` | Arithmetic, percentages, numeric calculations |
| `read_file` | Reading a CSV or Excel file in full |
| `search_document` | Any question about a PDF or large document |

---

## Dynamic Skills

Skills are tools loaded at startup from the `skills/` directory. Each skill is a pair of files:

- A `.json` file defining the OpenAI tool schema
- A `.py` file containing the Python function

### Adding a new skill (no core code changes)

**Step 1 — Create `skills/word_count.json`:**
```json
{
  "type": "function",
  "function": {
    "name": "word_count",
    "description": "Count the number of words in a string.",
    "parameters": {
      "type": "object",
      "properties": {
        "text": {
          "type": "string",
          "description": "The text to count."
        }
      },
      "required": ["text"]
    }
  }
}
```

**Step 2 — Create `skills/word_count.py`:**
```python
def word_count(text: str) -> str:
    return str(len(text.split()))
```

**Step 3 — Restart the agent.** The tool appears in the registry automatically.

```
Tools loaded: ['get_current_time', 'calculate', 'read_file',
               'search_document', 'get_random_number', 'word_count']
```

`skill_loader.py` discovers every `.json` file in `skills/`, imports the matching `.py` module, and registers the function. No changes to `tools.py`, `agent.py`, or any other file.

---

## Document Analysis — Design Explained

### The problem with naive document reading

A PDF like an annual report can contain 200+ pages and 500,000+ characters. Passing the full text to an LLM in one shot would:

1. Exceed the model's context window
2. Exhaust the token budget in one call
3. Overwhelm the model with irrelevant content

### The solution: chunked TF-IDF search

`document_search.py` implements a two-step approach:

**Step 1 — Parse and chunk (once, cached):**
`parsers.py` extracts the full text from the PDF. `document_search.py` splits it into overlapping 1,500-character chunks that respect page and paragraph boundaries. Financial tables stay intact. The chunks are cached in memory for the lifetime of the process.

**Step 2 — Rank by relevance (on every query):**
TF-IDF with bigrams scores each chunk against the user's query. The top 3 chunks (at most 4,000 characters total) are returned to the model. The model sees only the most relevant sections — not the entire document.

### Two parsers for two use cases

`parsers.py` exposes two functions:

| Function | Used by | Behaviour |
|---|---|---|
| `parse_file(path)` | `read_file` tool | Extracts text, truncates to 20,000 chars |
| `parse_file_full(path)` | `document_search` | Extracts complete text, no truncation |

The full-text version is needed so TF-IDF can rank across the *whole* document, not just the first 20,000 characters.

### Supported formats

| Format | Library | Notes |
|---|---|---|
| PDF | pdfplumber | Text-based PDFs only; scanned/image PDFs flagged clearly |
| CSV | pandas (stdlib fallback) | Handles encoding and malformed delimiters |
| Excel .xlsx | openpyxl | All sheets extracted; formulas resolved to values |
| Excel .xls | pandas + xlrd | Legacy format support |

---

## Design Decisions and Tradeoffs

### Why no agent framework?

Frameworks (LangChain, AutoGen, etc.) hide the tool loop, history management, and error handling behind layers of abstraction. Building these from scratch makes every behaviour explicit, debuggable, and easy to extend. It also demonstrates understanding of the underlying protocol, which is the point of the assignment.

### Why return the full message object from `get_response`?

The API returns either `.content` (text) or `.tool_calls` (function invocations) — sometimes both are present. Returning the full Pydantic object lets `agent.py` inspect both fields correctly without a second API call.

### Why SQLite over a JSON file?

SQLite gives atomic writes, multiple session support, and a queryable table for free — with no external dependency beyond the Python standard library. It also handles concurrent writes gracefully if the tool is ever run in parallel.

### Why snapshot rollback in `agent.chat()`?

```python
snapshot = list(self.messages)
self.messages.append({"role": "user", "content": user_input})
try:
    return self._run_loop()
except Exception:
    self.messages = snapshot   # restore on any failure
    raise
```

If the tool loop fails halfway through (network error, bad JSON, API rejection), the message history is restored to exactly the state before the user's message. The conversation is never left in a half-written state.

### Why trim history atomically?

The OpenAI API requires that every `role: "tool"` message is preceded by a matching `role: "assistant"` message containing `tool_calls`. Trimming across that boundary produces a 400 error. `_trim_history` walks forward past any orphaned tool-result messages before cutting.

### Why cap tool iterations at 6?

Without a cap, a misbehaving model could loop indefinitely. When the cap is hit, the model is called once more with tools disabled, guaranteeing a response is always returned.

### Why is `search_document` preferred over `read_file` for PDFs?

`read_file` returns a truncated slice of the file (first 20,000 characters). For a 200-page annual report, this is almost always the cover page and table of contents — never the financial statements. `search_document` uses TF-IDF to jump directly to the relevant section, regardless of where in the document it appears. The tool descriptions and system prompt enforce this routing.

---

## Edge-Case Handling

| Situation | Behaviour |
|---|---|
| Missing `OPENROUTER_API_KEY` | Clear error at startup, process exits immediately |
| Rate limit (429) or network error/timeout | Exponential backoff: waits 1s, 2s, 4s; raises after 3 attempts |
| Model returns no content | `(msg.content or "").strip()` — never crashes on None |
| Malformed tool JSON arguments | Error string returned to model; model explains to user |
| Unknown tool name | Error string returned to model |
| Tool raises an exception | Caught, returned as error string — runtime never crashes |
| Duplicate tool call detected | One-off system hint sent (not saved to history), final answer forced without tools |
| Iteration cap (6) reached | Final answer forced with tools disabled |
| Path outside the allowed folder | `access denied` — the agent can only open files in `AGENT_FILES_DIR` |
| Search finds nothing relevant | Says no section matched, instead of returning unrelated text |
| File not found | `read_file` / `search_document` return "Error: File not found" |
| Empty or image-only PDF | Clear error string returned to model |
| Unsupported file extension | Error listing supported formats |
| File too large | `read_file` truncates with notice; `search_document` searches full file |
| Corrupt session JSON | Session ignored, fresh conversation started |
| `KeyboardInterrupt` / `EOFError` | Clean exit with goodbye message |
| Tool loop error mid-history | Full snapshot rollback, history unchanged |
| Old `sessions.db` missing `updated_at` | Auto-migrated on startup |

---

## Evaluation

Measured on 30 fixed questions (`evaluation/cases.json`) with a real model, `gemini-3.5-flash-lite` on Google AI Studio's free tier:

| Metric | Result |
|---|---|
| Right tool chosen | **30/30 in all 3 runs** |
| Right answer | **29, 30 and 29 out of 30** across 3 runs |
| Model calls | 72 per run (1–7 per question) |

The questions cover:

- **Direct lookups:** the clock, arithmetic, both CSV files, and figures from Apple's 2025 10-K (iPhone net sales $209,586M, total net sales $416,161M, net income, R&D, Greater China, headcount, Services margin).
- **Reworded questions**, e.g. "How much money did Apple make selling Macs in FY25?"
- **Multi-step questions** that chain a lookup with calculations, e.g. iPhone's share of total sales (50.4%), net income growth (19.5%), the company with the lowest profit margin.
- **Robustness:** a question the report cannot answer, a question that needs no tool, and two attempts to read files outside the sandbox.

Tool selection was perfect in every run. The misses were on multi-step questions and differed between runs: one arithmetic slip, and one empty reply from the model after seven tool calls. The second exposed a robustness gap, so the agent now asks once more when a model returns an empty answer after using tools (covered by a test). Full table: [`evaluation/RESULTS.md`](evaluation/RESULTS.md).

Reproduce it for free (the run stops itself after 150 model calls, and reports token usage per question):

```bash
# .env
OPENROUTER_API_KEY=<Google AI Studio key>
OPENROUTER_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
OPENROUTER_MODEL=gemini-3.5-flash-lite

python -m evaluation.run
```

The first run surfaced a real compatibility bug: Gemini 3 attaches a "thought signature" to each tool call and rejects the next request if it is not sent back. The agent now returns tool calls unchanged, which also keeps it working with OpenAI models.

### Retrieval on its own (no model)

`python -m evaluation.retrieval` checks whether `search_document` returns the section that contains the answer, for 22 queries on the 10-K. It needs no API key and runs in CI on every push.

| Query type | Answer in top 1 | Answer in top 3 |
|---|---|---|
| Wording that matches the report (18) | 15/18 | **18/18** |
| Synonyms, e.g. "staff headcount", "R&D spending" (4) | 0/4 | 0/4 |
| **All (22)** | **15/22 (68%)** | **18/22 (82%)**, MRR 0.74 |

This shows exactly where TF-IDF stops: it is reliable when the query shares words with the document and blind to synonyms. In the full agent the model covers much of that gap by rewriting the user's question into report wording before searching (e.g. "money from Macs in FY25" was answered correctly end to end). Embedding-based retrieval is the natural next step, and this benchmark is ready to measure it. Full table: [`evaluation/retrieval_results.md`](evaluation/retrieval_results.md).

**Next step:** the same set on a second model. `gemini-3.5-flash` was tried but returned 503 "high demand" on Google's free tier, so no result is claimed for it.

---

## Concurrent Runtime and Load Testing

`runtime.py` serves many sessions at once from a thread pool. Each session has its own agent and history. Requests for different sessions run in parallel; requests for the same session run one at a time, in submission order (one queue per session), so a history is never written by two threads at once. Every finished turn is saved to SQLite.

```python
from runtime import Runtime
rt = Runtime(client, model, workers=32)
reply = rt.submit("alice", "What is 6 * 7?").result()
```

### Methodology: load testing with a mock LLM

The load test (`python -m evaluation.stress`) replaces the model API with a **mock LLM that responds after a fixed 0.5s delay**, the same technique used to load-test any backend that depends on a slow external service. Everything else is the real system: the thread pool, the per-session queues, the agent loop, real tool execution and real SQLite writes. Each request makes 2 model calls, runs 1 tool and saves the session once.

A mock is the right tool for this question because:

- **It isolates the runtime.** The test measures this code's own overhead and correctness under load, not the provider's network or queue.
- **It is reproducible.** A fixed delay gives the same numbers on every run; real API latency varies from minute to minute.
- **It is free and safe.** 500 real requests would be ~1,000 paid calls and would hit provider rate limits long before testing the runtime.

Answer quality with a real model is measured separately, in the [Evaluation](#evaluation) section.

### Results

| Run | Workers | Sessions | Requests | Throughput | Processing time per turn (avg / p95) | End-to-end avg | Errors | Sessions intact |
|---|---|---|---|---|---|---|---|---|
| Sequential | 1 | 20 | 20 | 1.0 req/s | 1.00s / 1.00s | 10.53s | 0 | 20/20 |
| Concurrent | 100 | 100 | 500 | 95.7 req/s | 1.00s / 1.00s | 3.06s | 0 | 100/100 |

- **~96× higher throughput** than sequential execution (84–96× across repeated runs on a 2-core machine).
- **No slowdown under load:** each turn takes 1.00s of processing at 100 concurrent sessions, the same as when running alone, so the runtime adds no measurable overhead per request.
- **Lower end-to-end wait:** all requests are submitted at once; with 5 turns queued per session, a request completes in 3.06s on average versus 10.53s sequentially.
- **0 errors, 0 cross-session leaks, turns kept in submission order:** every saved history contains exactly its own turns, in order (also checked by `tests/test_runtime.py`). CI caught an early version that used a plain lock, which does not guarantee order; the runtime now keeps one FIFO queue per session.

### Running against a real provider

In production, throughput is set by the provider's rate limits rather than by the runtime, so the pool size is a setting (`workers=`) to match your quota. Rate-limit errors, timeouts and dropped connections are retried with exponential backoff (`llm.py`), and a failed turn rolls back cleanly without corrupting the session.

Full output: [`evaluation/stress_results.md`](evaluation/stress_results.md).

---

## Limitations

- **No streaming of tool-augmented responses.** True token-by-token streaming with tool calls requires restructuring the loop around async generators; left out to keep the architecture clear.
- **Scanned PDFs are not supported.** `pdfplumber` extracts embedded text only. OCR is out of scope.
- **TF-IDF is keyword-based.** Semantic similarity (embeddings) would handle paraphrased queries better, but requires an external embedding API or a local model.
- **No authentication.** `runtime.py` keeps sessions separate, but there is no login or per-user access control.
- **Process-scoped document cache.** Parsed documents are cached per run, keyed by path and modification time, so edited files are re-read; a restart re-parses everything.

---


## Testing Instructions

### Automated tests

```bash
pip install pytest
python -m pytest -q
```

22 tests run in a few seconds with a scripted fake model, so no API key or network is needed. They cover the agent loop (tool call → result → answer, duplicate-call guard, iteration cap, rollback on error, history trimming that never orphans a tool result), the tools (calculator safety, unknown tools, bad JSON, file-folder restriction, "not found" search results, cache refresh after edits), network retries, config validation SQLite session round-trips, evaluation scoring, and parallel sessions staying separate and ordered.

### Manual checks

### 1. Verify startup and tool registration
```bash
python main.py
```
Expected:
```
Tools loaded: ['get_current_time', 'calculate', 'read_file', 'search_document', 'get_random_number']
```

### 2. Test each built-in tool
```
You: What time is it?
# Expected: calls get_current_time, returns real timestamp

You: What is 15% of 84700?
# Expected: calls calculate("84700 * 0.15"), returns 12705.0

You: Read sample_files/finance_data.xlsx
# Expected: calls read_file, returns spreadsheet contents

You: What were Apple's total net sales in 2025? File: sample_files/apple_annual_report.pdf
# Expected: calls search_document, returns relevant chunks, answers correctly
```

### 3. Test session persistence
```bash
python main.py --session test1
You: My name is Alex
You: exit

python main.py --session test1
You: What is my name?
# Expected: "Your name is Alex."

python main.py --list-sessions
# Expected: table showing "test1" with timestamp
```

### 4. Test the dynamic skill
```
You: Give me a random number between 50 and 100
# Expected: calls get_random_number(minimum=50, maximum=100)
```

### 5. Test edge cases
```bash
# Empty file
touch sample_files/empty.csv
You: Read sample_files/empty.csv
# Expected: "Error: File is empty"

# Unsupported type
touch sample_files/data.json
You: Read sample_files/data.json
# Expected: "Error: Unsupported file type '.json'. Supported: .pdf, .csv, .xlsx, .xls"

# Missing file
You: Read does_not_exist.pdf
# Expected: "Error: File not found"

# Outside the allowed folder
You: Read /etc/passwd
# Expected: "Error: access denied: files must be inside .../sample_files"
```

---

## Submission Checklist

- [x] Manual LLM → tool → LLM loop implemented from scratch
- [x] No agent frameworks used (no LangChain, AutoGen, CrewAI, or similar)
- [x] Tool calling using the OpenAI Python SDK
- [x] Conversation memory within and across sessions
- [x] SQLite session persistence with `--session` flag
- [x] Dynamic skill loading from `skills/*.json` + `skills/*.py`
- [x] PDF parsing via pdfplumber
- [x] CSV parsing via pandas (stdlib fallback)
- [x] Excel parsing via openpyxl / xlrd
- [x] Smart document search via TF-IDF
- [x] Configurable model via `.env`
- [x] Rollback on error
- [x] History trimming
- [x] Duplicate-call guard (infinite loop prevention)
- [x] Rate-limit and network-error retries with exponential backoff
- [x] File access restricted to one folder
- [x] Automated test suite (pytest, fake model)
- [x] Clear error messages for all failure modes

---

## Submission Notes

This project was built in Python using the raw OpenAI SDK against OpenRouter. No agent frameworks were used at any layer.

Development was assisted by Claude (Anthropic) and ChatGPT (OpenAI) for code review, debugging, and architectural guidance. All generated suggestions were reviewed, tested, understood, and iteratively refined. The architecture was intentionally kept minimal: each file has a single clear responsibility, and the tool-calling loop is visible in full in `agent.py`.


