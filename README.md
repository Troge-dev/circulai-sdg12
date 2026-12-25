# CirculAI — UN SDG 12 Waste & Circularity Advisor

CirculAI is an applied UN SDG 12 (Responsible Consumption and Production) advisor built for Philippine cafes, SMEs, and university campuses. Instead of giving generic sustainability trivia, it combines a LangGraph tool-using workflow, deterministic Python calculations, and nine authentic UN, Ellen MacArthur Foundation, and Philippine legal sources (RA 9003, RA 11898, and DENR DAO 2023-02).

> **Scope Notice:** CirculAI provides operational planning estimates only, not official DENR or government compliance certificates.

## 🔗 Project Workflow

```mermaid
flowchart TD
    U["Browser UI (web/chat.js)"] -->|"POST /api/chat"| API["FastAPI Server (main.py): Cookie Session & Lock"]
    API --> LG["LangGraph StateGraph: decide (max 4 steps)"]
    LG -->|"Broad query without metrics"| DIAG["Diagnostic Check: Ask 3 Questions (under 90 words)"]
    LG -->|"Audit, policy, readiness, or 5R"| LLM["Multi-Model Controller: Gemini 3.5 Flash-Lite + DeepSeek Backup"]
    LLM --> TOOLS["4 Pydantic Tools: Policy RAG, Decimal Math, Readiness, 5R"]
    TOOLS --> OBS["Observations Scratchpad (4,000-char cap)"]
    OBS --> LG
    DIAG --> OUT["Citation-First Pure-DOM Reply & 10-Message Session Memory"]
    LG -->|"Final answer"| OUT
    OUT --> U
```

1. **User Message (`web/chat.js` -> `main.py`):** The browser sends `POST /api/chat` (`1` to `1,500` characters). FastAPI assigns an HTTP-only `ds314_session` cookie and prevents overlapping turns with a per-session lock (`409` on rapid double-clicks).
2. **Diagnostic Check & Routing (`agent/prompt.py` + `agent/workflow.py`):** A bounded LangGraph `StateGraph` (`START -> decide -> execute_tool -> decide -> END`, max `4` decisions) asks three targeted diagnostic questions (under `90` words) when user metrics are missing, or routes directly to specialized tools.
3. **Resilient Model Controller (`agent/controller.py`):** Runs `gemini-3.5-flash-lite` as primary with automatic transient failover (`gemini-3.5-flash`, `gemini-3.1-flash-lite`) plus an `httpx` DeepSeek API backup (`deepseek-flash` / `deepseek-v4-pro`) when `DEEPSEEK_API_KEY` is configured.
4. **Deterministic Tools & RAG (`tools/`):** Executes validated Pydantic v2 (`extra="forbid"`) tools capped at `4,000` characters per output, combining exact `Decimal` arithmetic with cached `pypdf` retrieval across nine official documents.
5. **Citation-First Reply & Memory (`agent/memory.py` + `web/chat.js`):** Renders deduplicated document source pills above a pure-DOM Markdown response (zero `innerHTML`) while preserving a `10`-message sliding session window (`100` max sessions, `3,600`-second idle TTL).

## 🔗 Interface Preview

### Final Pixel Paper and Eco-Green Interface

Custom circular recycle-bot logo, permanent planning-estimate disclaimer, four one-click starter scenario cards that auto-hide once chatting begins, Citation-First source pills, and XSS-safe Markdown formatting.

![CirculAI Final Web Interface](assets/interface-home.png)

### Earlier V1 Interface Baseline

Initial eco-green frontend baseline before adding pure-DOM Markdown rendering, Pixel Paper styling, and the Citation-First source shelf.

![CirculAI V1 Web Interface](assets/interface-v1.png)

## 🔗 Core Components

| Path | Role in CirculAI |
| :--- | :--- |
| `main.py` | FastAPI server, static `/web` hosting, cookie sessions, and `/api/chat` lock protection |
| `agent/` | System prompt rules, multi-provider LLM controller, LangGraph workflow, and RAM session memory |
| `tools/` | Pydantic v2 tool registry, cached `pypdf` RAG retriever, and deterministic `Decimal` audit tools |
| `knowledge/` | Nine authentic UNSD, Ellen MacArthur Foundation, and Philippine policy documents |
| `web/` | HTML/CSS Pixel Paper × eco-green UI and zero-`innerHTML` Markdown client |
| `tests/` | Seven automated unit/integration tests and an eight-case live Topic 8 evaluation suite |

**Registered Pydantic Tools (`tools/registry.py`)**
- `search_sdg_policy`: Keyword + legal-phrase retrieval (`900`-char chunks, `150`-char overlap, max `2` chunks per source file) across UN SDG 12 indicators, EMF circularity briefs, RA 9003, RA 11898, and DENR DAO 2023-02.
- `calculate_waste_impact`: Exact `Decimal` (`ROUND_HALF_UP`) calculation of annual kg diverted, gross PHP spend avoided, and conservative CO2e proxy avoidance.
- `score_circularity_readiness`: Grades operational readiness from `0` to `100` across five SDG 12 and Philippine policy criteria.
- `recommend_5r_interventions`: Generates setting-specific Refuse, Reduce, Reuse, Repurpose, and Recycle steps for `sme_cafe` or `university_campus`.

## 🔗 Local Setup and Testing

Use Python 3.11 or 3.12 in the project root folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GEMINI_API_KEY` inside `.env` (and optionally `DEEPSEEK_API_KEY` as backup), then start the server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Run automated verification:

```powershell
# Unit & integration tests (7/7)
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# Live Topic 8 behavioral, memory & guardrail evaluation (8/8)
.\.venv\Scripts\python.exe tests\eval_guardrails.py
```

## 🔗 Deployment

Configured for Render via `render.yaml` (`PYTHON_VERSION=3.12.7`):

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `python -m uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Environment variables:** `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `GEMINI_THINKING_LEVEL=low`, `LLM_PROVIDER=gemini`, plus optional `DEEPSEEK_API_KEY` and `DEEPSEEK_MODEL=deepseek-flash`.

Keep `.env` out of GitHub at all times.

## 🔗 Team

- **Rogelio Q. Mandamian III** — Backend, Agentic Workflow, RAG, Tools, and Evaluation
- **Ashlanie** — Frontend Branding, UX, QA, and Documentation
