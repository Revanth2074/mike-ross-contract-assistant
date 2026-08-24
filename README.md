# Mike Ross — Enterprise Vendor Contract Review Assistant

A multi-agent contract review copilot built for the Agentic AI & RAG Capstone (Problem Statement 6).
Reads a vendor contract the way a sharp, playbook-fluent legal associate would: extract the clauses
that matter, flag what's risky against the firm's own risk playbook, and hand back a severity-ranked
brief the legal team can trust — and cross-examine.

This is a **hybrid rebuild** combining the best parts of two starter repos:

| From `enterprise-contract-risk-assistant` | From `Contract-Review-Assistant` |
|---|---|
| Deterministic recommendation engine & risk-matrix logic (ported to Python, `app/services/recommendation.py`) | Folder shape / FastAPI-first intent — otherwise rebuilt, as it had no working LLM calls, no RAG, and no real analysis logic |
| OpenRouter-as-LLM-provider pattern | — |
| The idea of an execution record capturing node status per run | — |

Everything else — the LangGraph parallel/sequential graph, the pgvector RAG layer (missing in both
source repos), the internal risk playbook, the frontend model switcher — is new, built specifically
to satisfy the problem statement's rubric, workflow, and stack requirements below.

## Why this satisfies the brief

**Expected workflow** — `ingest_node (SEQ)` → `[extract_node ⟂ risk_node] (PAR, per section)` →
`summarize_node (SEQ)`, implemented as an actual LangGraph `StateGraph` with the `Send` API for
per-section fan-out (see `backend/app/graph/build_graph.py`). Extraction and risk-flagging are
dispatched from the *same* conditional edge, so they run in the same LangGraph superstep — genuinely
parallel, neither agent waits on the other.

**Expected stack** — FastAPI backend, React frontend, PostgreSQL (+ `pgvector` extension for the
vector store), RAG over a template/precedent library and an internal risk playbook, LangGraph in
place of CrewAI (explicitly allowed as an equivalent per the brief).

**Evaluation rubric**
- *Clause Extraction Accuracy (35%)* — `extract_node` grounds every extraction in retrieved
  precedent examples and only reports a category it finds verbatim evidence for in that section.
- *Risk-Flagging Precision (40%)* — `risk_node` may only flag a risk it can tie to a specific,
  retrieved `playbook_rule_id` — never a generic notion of "legal risk." This is the single biggest
  lever against false positives (the brief's key challenge #3).
- *Summary Faithfulness (25%)* — `summarize_node`'s narrative LLM call only ever sees the already-
  extracted clauses/risks/metadata, never the raw contract text again, and the risk matrix +
  recommendation are computed **deterministically in code** (`recommendation.py`), not asked of the
  model — nothing for it to hallucinate there.

## Repo layout

```
backend/                FastAPI + LangGraph + pgvector RAG
  app/
    main.py             FastAPI app, CORS, startup DB init
    config.py            settings incl. model list + fallback chain
    domain.py             clause categories, risk dimensions, recommendation codes
    models.py            SQLAlchemy models (Contract, Clause, RiskFlag, PlaybookRule, Precedent, ...)
    schemas.py           Pydantic request/response models
    seed_data.py          starter risk playbook + precedent library content
    services/
      document_parser.py  PyMuPDF ingestion + heading-based section splitting
      embeddings.py        local sentence-transformers (BAAI/bge-small-en-v1.5, zero-cost)
      retrieval.py          pgvector similarity search over playbook rules + precedents
      openrouter_client.py  OpenRouter chat-completions client, JSON retries, model fallback chain
      recommendation.py     deterministic risk-matrix + recommendation engine
      qa.py                 grounded follow-up Q&A, backed by conversation_messages table
    graph/
      state.py             LangGraph state incl. operator.add reducers for parallel fan-in
      nodes.py             ingest_node, extract_node, risk_node, summarize_node
      build_graph.py        StateGraph assembly with Send-based PAR fan-out
    routers/               contracts (analyze/executions), chat (ask), models, health
  seed.py                run once to embed + load the playbook/precedent library
  requirements.txt
  .env.example
  Dockerfile

frontend/                React + TypeScript + Vite
  src/
    components/
      ModelSelector.tsx    OpenRouter model dropdown, defaults to Ox Alpha
      UploadPanel.tsx       drag/drop PDF or paste text
      ReportView.tsx         recommendation banner + tabs (summary/clauses/risks)
      ClauseTable.tsx, RiskList.tsx, QAPanel.tsx
    api.ts, types.ts
  Dockerfile

sample-contracts/
  sample_vendor_agreement.txt   deliberately contains several playbook red flags for demo/testing

docker-compose.yml        one command: db (pgvector) + backend + frontend
```

## Running it

### Option A — Docker Compose (fastest path to a working demo)

```bash
cp backend/.env.example backend/.env
# edit backend/.env and set OPENROUTER_API_KEY (free key: https://openrouter.ai/keys)

docker compose up --build
```

- Backend: http://localhost:8000/docs (FastAPI auto-docs)
- Frontend: http://localhost:5173
- The backend container runs `seed.py` automatically before starting the API, so the playbook and
  precedent library are populated on first boot.

### Option B — Run locally without Docker

```bash
# 1. Postgres with pgvector (any Postgres 16+ with the extension available works)
createdb mike_ross
psql mike_ross -c "CREATE EXTENSION IF NOT EXISTS vector"

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # set OPENROUTER_API_KEY and DATABASE_URL
python seed.py
uvicorn app.main:app --reload

# 3. Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Then open http://localhost:5173, pick a model (defaults to Ox Alpha), and upload
`sample-contracts/sample_vendor_agreement.txt` to see a full run — it's written to trip several of
the seeded playbook rules (unlimited liability, 15-day auto-renewal notice, one-sided indemnification,
10-day payment terms with 3%/month interest, "as-is" warranty disclaimer).

## Model selection & fallback

The frontend's model dropdown (`GET /api/v1/models`) is populated from `Settings.available_models`
in `backend/app/config.py`. **Ox Alpha** (`stealth/ox-alpha`, a free OpenRouter stealth model with a
1M-token context window) is the default. Whatever the user picks is sent per-request; if that model's
call fails (rate limit, 402, outage), `openrouter_client.call_json_llm()` automatically retries down
the configured fallback chain — `Llama 3.3 70B → DeepSeek V3 → Gemma 3 27B`, all free-tier — so a
single stealth model being pulled or repriced never breaks a run mid-pipeline.

Update the model list in `config.py` (or `DEFAULT_FALLBACK_MODELS` in `.env`) if any of these free
IDs are retired — check https://openrouter.ai/models?max_price=0 for current availability.

## Known limitations / next steps

- Section-boundary detection is heading-based with a fixed-size fallback — works well on
  numbered/ALL-CAPS contract formats, less so on heavily stylized or scanned-image PDFs (no OCR yet).
- The playbook and precedent library in `seed_data.py` are a starter set (15 clause categories,
  ~19 rules) — a real deployment would load the legal team's actual playbook.
- Conversation memory is a plain Postgres table rather than LangGraph's `PostgresSaver`
  checkpointer — simpler and reliable for this scope; swapping in `PostgresSaver` is the natural
  upgrade if the Q&A flow needs to become a full graph of its own.
- No RAGAS harness is wired in yet; `summary faithfulness` should be evaluated by running RAGAS's
  faithfulness metric against `execution.result.summary` using `clauses` + `risks` as the retrieved
  context.
