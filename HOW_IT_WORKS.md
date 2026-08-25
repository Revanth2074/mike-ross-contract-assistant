# Mike Ross — How It Works

Mike Ross is a **local vendor contract review assistant**. You upload or paste a contract, and the app extracts key clauses, flags risks against an internal playbook, scores the contract, and lets you ask follow-up questions — all grounded in the actual contract text.

> **Disclaimer:** This tool assists contract review. It does not provide legal advice.

---

## What We Use (Tech Stack)

| Layer | Technology | Purpose |
|---|---|---|
| **Backend API** | FastAPI + Uvicorn | REST API, file upload, orchestration |
| **Agent workflow** | LangGraph | Multi-step, parallel contract analysis pipeline |
| **LLM** | NVIDIA Build API (primary) | Clause extraction, metadata, executive summary, Q&A |
| **LLM fallbacks** | Llama 3.3 70B, Nemotron 49B | Automatic fallback if primary model fails |
| **Embeddings** | `BAAI/bge-small-en-v1.5` (local) | Semantic search for playbook rules & precedents |
| **Database** | SQLite (default) / PostgreSQL | Contracts, reports, chat history, RAG corpus |
| **ORM** | SQLAlchemy | Data models and persistence |
| **PDF parsing** | PyMuPDF | Extract text from searchable PDFs |
| **Frontend** | React + TypeScript + Vite | Upload UI, report tabs, Q&A panel |
| **Validation** | Pydantic | Request/response schemas |

**No Docker required** — everything runs natively on your machine.

---

## High-Level Architecture

```text
┌─────────────────────────────────────────────────────────────────┐
│                     React Frontend (port 5173)                    │
│   Upload / Paste → Model Select → Report View → Q&A Panel        │
└────────────────────────────┬────────────────────────────────────┘
                             │  /api/v1/*  (proxied to backend)
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   FastAPI Backend (port 8000)                     │
│  contracts router │ chat router │ models router │ health         │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│              LangGraph Pipeline (build_graph.py)                  │
│                                                                   │
│   ingest_node (SEQ)                                               │
│        │                                                          │
│        ├──► extract_node × N sections  (PARALLEL)                 │
│        └──► risk_node    × N sections  (PARALLEL)                 │
│                    │                                              │
│                    ▼                                              │
│            summarize_node (SEQ)                                   │
└────────────────────────────┬────────────────────────────────────┘
                             │
          ┌──────────────────┼──────────────────┐
          ▼                  ▼                  ▼
    SQLite DB         NVIDIA LLM         Local Embeddings
  (contracts,         (extraction,        (BGE model for
   clauses,            summary, Q&A)        RAG retrieval)
   risks, chat)
```

See **[Code Map](#code-map--which-file-handles-what)** below for the full file-to-responsibility breakdown.

---

## Code Map — Which File Handles What

Every major part of the system maps to specific files in the repo. Use this as a navigation guide when reading or changing the code.

### Repository layout

```text
backend/
  app/
    main.py                  FastAPI app entry, CORS, router registration
    config.py                Environment settings, model catalog, DB URL
    database.py              SQLAlchemy engine, session, init_db()
    domain.py                15 clause categories, risk dimensions, constants
    models.py                SQLAlchemy ORM tables (Contract, Clause, Risk, etc.)
    schemas.py               Pydantic request/response models for the API
    seed_data.py             Static playbook rules + precedent text (20 + 10)
    graph/
      build_graph.py         LangGraph wiring, fan-out/fan-in, run_pipeline()
      state.py               GraphState TypedDict shared across all nodes
      nodes.py               ingest, extract, risk, summarize node implementations
    routers/
      contracts.py           Analyze upload/text, executions, persist results
      chat.py                POST /chat/ask — follow-up Q&A endpoint
      models.py              GET /models — UI model list + fallback chain
      health.py              GET /health — liveness check
    services/
      document_parser.py     PDF/TXT extraction, section splitting
      embeddings.py          Local BGE model load + embed/embed_one
      retrieval.py           Cosine-distance RAG for rules & precedents
      llm_client.py          NVIDIA/Groq/Gemini/Mistral calls, JSON retry
      recommendation.py      Risk matrix, recommendation, contract status
      qa.py                  Grounded follow-up Q&A + conversation memory
  seed.py                    CLI to embed and load playbook + precedents into DB
  tests/                     Regression tests for graph, RAG, guardrails, QA

frontend/
  src/
    main.tsx                 React entry point
    App.tsx                  Main layout, upload flow, history sidebar
    api.ts                   HTTP client for all backend endpoints
    types.ts                 TypeScript types mirroring backend schemas
    components/
      UploadPanel.tsx        File upload + paste-text UI
      ModelSelector.tsx      LLM model dropdown
      ReportView.tsx         Report tabs (summary, clauses, risks, matrix)
      ClauseTable.tsx        15-category clause table
      RiskList.tsx           Severity-ranked risk evidence list
      QAPanel.tsx            Follow-up question chat UI
  vite.config.ts             Dev server + /api proxy to port 8000

sample-contracts/            15 evaluation contracts + MANIFEST.md
HOW_IT_WORKS.md              This document
README.md                    Setup, config, and validation instructions
```

### Backend — file responsibilities

| File | Handles |
|---|---|
| `backend/app/main.py` | Creates the FastAPI app, enables CORS, mounts all routers, runs `init_db()` on startup |
| `backend/app/config.py` | Reads `.env` — API keys, model names, DB URL, upload limits, CORS origins |
| `backend/app/database.py` | SQLAlchemy engine/session factory; creates tables via `init_db()` |
| `backend/app/domain.py` | Single source of truth for 15 clause categories, severity levels, recommendation codes |
| `backend/app/models.py` | ORM models: `Contract`, `ContractSection`, `Clause`, `RiskFlag`, `Execution`, `PlaybookRule`, `Precedent`, `ConversationMessage` |
| `backend/app/schemas.py` | API shapes: `AnalyzeTextRequest`, `ExecutionOut`, `AskRequest`, `AskResponse`, etc. |
| `backend/app/seed_data.py` | Raw playbook rule definitions (regex patterns, severity) and precedent examples |

### LangGraph pipeline — file responsibilities

| File | Handles |
|---|---|
| `backend/app/graph/build_graph.py` | Builds the graph; `_dispatch_parallel_branches()` fans out extract + risk per section; `run_pipeline()` is the entry point |
| `backend/app/graph/state.py` | `GraphState` — the shared dict passed between nodes (sections, clause_results, risk_results, summary, etc.) |
| `backend/app/graph/nodes.py` | **`ingest_node`** — calls document parser, saves sections<br>**`extract_node`** — RAG precedents + LLM extraction + span validation<br>**`risk_node`** — RAG playbook rules + regex pattern matching<br>**`summarize_node`** — merge clauses, score, metadata, summary, recommendation |

### Services — file responsibilities

| File | Handles |
|---|---|
| `backend/app/services/document_parser.py` | `extract_text()` for PDF/TXT; `split_into_sections()` using heading heuristics |
| `backend/app/services/embeddings.py` | Loads `BAAI/bge-small-en-v1.5`; `embed()` / `embed_one()` for vector generation |
| `backend/app/services/retrieval.py` | `retrieve_playbook_rules()` and `retrieve_precedents()` — cosine distance + mandatory regex inclusion |
| `backend/app/services/llm_client.py` | `call_json_llm()` — provider routing, JSON fence stripping, retry on parse failure, model fallback chain |
| `backend/app/services/recommendation.py` | `compute_risk_matrix()`, `determine_recommendation()`, `contract_status()`, `absence_flags()`, `compute_confidence()` |
| `backend/app/services/qa.py` | `answer_question()` — loads stored clauses/risks/summary, handles previous-question recall, saves chat history |

### API routers — file responsibilities

| File | Endpoint(s) | Handles |
|---|---|---|
| `backend/app/routers/contracts.py` | `POST /analyze`, `POST /analyze-file`, `GET /executions`, `GET /executions/{id}` | File validation, duplicate hash check, calls `run_pipeline()`, persists clauses/risks, records execution status |
| `backend/app/routers/chat.py` | `POST /ask` | Validates contract exists, delegates to `qa.answer_question()` |
| `backend/app/routers/models.py` | `GET /models` | Returns selectable models and fallback chain from config |
| `backend/app/routers/health.py` | `GET /health` | Returns `{"status": "ok"}` |

### Frontend — file responsibilities

| File | Handles |
|---|---|
| `frontend/src/App.tsx` | Root layout, orchestrates upload → analyze → display report; recent history sidebar |
| `frontend/src/api.ts` | `analyzeFile()`, `analyzeText()`, `getExecution()`, `getModels()`, `askQuestion()` |
| `frontend/src/types.ts` | TypeScript interfaces for execution results, clauses, risks, models |
| `frontend/src/components/UploadPanel.tsx` | Drag-and-drop file upload and "paste text instead" toggle |
| `frontend/src/components/ModelSelector.tsx` | Fetches models from API, lets user pick LLM |
| `frontend/src/components/ReportView.tsx` | Tabbed report: recommendation banner, summary, clauses, risks, matrix, confidence |
| `frontend/src/components/ClauseTable.tsx` | Renders the 15 clause categories with present/absent status and text spans |
| `frontend/src/components/RiskList.tsx` | Renders severity-ranked risks with evidence spans and section refs |
| `frontend/src/components/QAPanel.tsx` | Chat input for follow-up questions; displays grounded answers |
| `frontend/vite.config.ts` | Dev server on port 5173; proxies `/api/*` → `http://localhost:8000` |

### Seed, tests, and sample data

| File / folder | Handles |
|---|---|
| `backend/seed.py` | One-time setup: embeds playbook rules + precedents and inserts into DB |
| `backend/tests/` | 17 regression tests — graph concurrency, extraction guardrails, risk rules, retrieval, QA recall, schemas |
| `sample-contracts/` | 15 evaluation contracts; `sample_vendor_agreement.txt` for quick demo |

---

## End-to-End Process

Each step below lists the **code files** that implement it.

### Step 1 — User submits a contract

The user can either:

- **Upload** a searchable `.pdf` or `.txt` file (up to 15 MB), or
- **Paste** contract text directly in the UI.

The frontend sends the contract to:

- `POST /api/v1/contracts/analyze-file` (file upload), or
- `POST /api/v1/contracts/analyze` (pasted text)

The backend:

1. Extracts text from the file (PDF via PyMuPDF).
2. Hashes the text to detect duplicates — if the same contract was already analyzed, it returns the prior report instead of re-running the pipeline.
3. Creates a `Contract` record and an `Execution` record (status: `running`).
4. Starts the LangGraph pipeline.

**Code:** `frontend/src/components/UploadPanel.tsx` → `frontend/src/api.ts` → `backend/app/routers/contracts.py` (`analyze_text`, `analyze_file`) → `backend/app/services/document_parser.py` (`extract_text`)

### Step 2 — Ingest (sequential)

**Node:** `ingest_node`

- Parses the raw contract text into **sections** (by headings or fixed-size chunks).
- Saves each section to the database (`ContractSection` table).
- Outputs a list of sections for the next stage.

**Code:** `backend/app/graph/nodes.py` (`ingest_node`) → `backend/app/services/document_parser.py` (`split_into_sections`) → `backend/app/models.py` (`ContractSection`)

### Step 3 — Parallel analysis per section

For **each section**, two independent tasks run **in parallel**:

#### A. Clause extraction (`extract_node`)

- Retrieves **precedent examples** from the database using semantic search (embeddings + cosine distance).
- Sends the section text + precedents to the LLM.
- The LLM identifies which of the **15 clause categories** appear in that section.
- Extracted spans are **validated** — they must exist verbatim in the source text (no hallucinated quotes).

**Code:** `backend/app/graph/nodes.py` (`extract_node`, `_validate_extracted_clauses`, `_source_verbatim_span`) → `backend/app/services/retrieval.py` (`retrieve_precedents`) → `backend/app/services/llm_client.py` (`call_json_llm`) → `backend/app/domain.py` (`CLAUSE_CATEGORIES`)

**15 clause categories:**

Confidentiality, Intellectual Property, Limitation of Liability, Indemnification, Termination, Force Majeure, Data Protection, Payment Terms, Warranty, Service Levels, Change Management, Governing Law, Dispute Resolution, Assignment, Insurance Requirements

#### B. Risk evaluation (`risk_node`)

- Retrieves **playbook rules** from the database (semantic search + mandatory literal pattern matches).
- Checks each rule's **regex red-flag pattern** against the section text.
- A risk is emitted **only when a pattern actually matches** — severity, rationale, and evidence come from the playbook rule, not from LLM guesswork.

**Code:** `backend/app/graph/nodes.py` (`risk_node`, `_evaluate_pattern_risks`, `_triggered_rule_matches`) → `backend/app/services/retrieval.py` (`retrieve_playbook_rules`)

Both branches run concurrently via LangGraph `Send` fan-out. Concurrency is capped at 2 to stay within LLM rate limits.

**Code:** `backend/app/graph/build_graph.py` (`_dispatch_parallel_branches`, `run_pipeline` with `max_concurrency: 2`)

### Step 4 — Summarize (sequential fan-in)

**Node:** `summarize_node`

Waits for all extract and risk tasks to finish, then:

1. **Merges clauses** across sections — picks the highest-confidence span per category; marks missing categories as absent.
2. **Collects all risks** from every section.
3. **Computes risk matrix** deterministically (commercial, legal, operational, compliance scores + overall score).
4. **Extracts metadata** (title, parties, dates, value, governing law, etc.) via a lightweight LLM call.
5. **Generates executive summary** from structured data only — the LLM never sees raw contract text at this stage.
6. **Determines recommendation** (e.g. `READY_FOR_REVIEW`, `LEGAL_REVIEW_REQUIRED`, `HIGH_RISK_IMMEDIATE_REVIEW`) using rule-based logic, not LLM judgment.
7. **Sets contract status** label based on risk scores and high-severity count.

**Code:** `backend/app/graph/nodes.py` (`summarize_node`, `_merge_clauses`) → `backend/app/services/recommendation.py` (`compute_risk_matrix`, `determine_recommendation`, `contract_status`, `absence_flags`, `compute_confidence`) → `backend/app/services/llm_client.py` (metadata + summary calls)

### Step 5 — Persist and return report

Results are saved to:

- `Execution.result` — full report JSON
- `Clause` table — extracted clauses (for Q&A grounding)
- `RiskFlag` table — flagged risks (for Q&A grounding)

The frontend displays tabs for:

- **Recommendation** and contract status
- **Executive summary**
- **Extracted clauses** (15 categories)
- **Risk evidence** with section references
- **Risk matrix** scores
- **Confidence** metrics

**Code:** `backend/app/routers/contracts.py` (`_persist_result`, `_run_and_record`) → `backend/app/models.py` (`Execution`, `Clause`, `RiskFlag`) → `frontend/src/components/ReportView.tsx`, `ClauseTable.tsx`, `RiskList.tsx`

### Step 6 — Follow-up Q&A (optional)

After the report is delivered, the user can ask questions like:

- *"Why was termination flagged?"*
- *"What was my immediately previous question?"*

The Q&A service (`POST /api/v1/chat/ask`):

- Loads the contract's **already-extracted clauses, risks, and summary** from the database.
- Includes recent **conversation history** (scoped by contract + thread).
- Answers only from this grounded data — it does not re-read or re-interpret the raw contract.
- Stores each exchange in `ConversationMessage` for thread continuity.

**Code:** `frontend/src/components/QAPanel.tsx` → `frontend/src/api.ts` (`askQuestion`) → `backend/app/routers/chat.py` → `backend/app/services/qa.py` (`answer_question`) → `backend/app/models.py` (`ConversationMessage`)

---

## RAG (Retrieval-Augmented Generation)

The app uses two knowledge bases, seeded by `python seed.py`:

| Corpus | Count | Used by | Purpose |
|---|---|---|---|
| **Playbook rules** | 20 | `risk_node` | Red-flag patterns, severity bands, rationales |
| **Precedents** | 10 | `extract_node` | Example clause language for calibration |

**How retrieval works:**

1. The section text is embedded locally using `BAAI/bge-small-en-v1.5`.
2. Cosine distance ranks stored rules/precedents in the database.
3. For playbook rules, any rule whose **literal regex pattern** matches the section is always included — even if semantic ranking would miss it.

Embeddings are stored in SQLite alongside the rest of the app data. No separate vector database is needed.

**Code:** `backend/seed.py` → `backend/app/seed_data.py` → `backend/app/services/embeddings.py` → `backend/app/services/retrieval.py` → `backend/app/models.py` (`PlaybookRule`, `Precedent`)

---

## Correctness Guardrails

LLM output is treated as **untrusted** until validated:

| Guardrail | What it prevents | Code |
|---|---|---|
| Verbatim span validation | LLM inventing or paraphrasing clause text | `nodes.py` → `_source_verbatim_span`, `_validate_extracted_clauses` |
| Pattern-only risk emission | LLM guessing risks without playbook evidence | `nodes.py` → `_evaluate_pattern_risks`; `retrieval.py` → mandatory regex inclusion |
| Deterministic risk matrix | LLM self-scoring dimensions inconsistently | `recommendation.py` → `compute_risk_matrix` |
| Deterministic recommendation | LLM choosing review actions arbitrarily | `recommendation.py` → `determine_recommendation`, `contract_status` |
| Structured-only summary input | Summary claims not backed by extracted data | `nodes.py` → `summarize_node` (LLM receives JSON, not raw text) |
| JSON retry + model fallback | Malformed LLM responses killing the pipeline | `llm_client.py` → `call_json_llm`, `_strip_json_fence`, provider chain |
| Duplicate detection | Re-analyzing identical contracts unnecessarily | `contracts.py` → SHA-256 text hash check in `analyze_file` |

---

## Database Schema (Key Tables)

| Table | Stores |
|---|---|
| `contracts` | Uploaded/pasted contracts, text hash, status |
| `contract_sections` | Parsed sections with references |
| `clauses` | Final merged clause extraction results |
| `risk_flags` | Playbook-grounded risk findings |
| `executions` | Pipeline runs, results, model used, node trace |
| `playbook_rules` | Risk rules with embeddings and regex patterns |
| `precedents` | Example clause text with embeddings |
| `conversation_messages` | Q&A thread history per contract |

Default database file: `backend/mike_ross.db` (SQLite).

**Code:** `backend/app/models.py` (table definitions) · `backend/app/database.py` (engine + `init_db`)

---

## API Endpoints

| Method | Path | Description | Code |
|---|---|---|---|
| `GET` | `/health` | Service health check | `routers/health.py` |
| `GET` | `/api/v1/models` | Available LLM models and fallback order | `routers/models.py` |
| `POST` | `/api/v1/contracts/analyze` | Analyze pasted contract text | `routers/contracts.py` → `analyze_text` |
| `POST` | `/api/v1/contracts/analyze-file` | Analyze uploaded PDF or TXT | `routers/contracts.py` → `analyze_file` |
| `GET` | `/api/v1/contracts/executions` | List recent executions (up to 50) | `routers/contracts.py` → `list_executions` |
| `GET` | `/api/v1/contracts/executions/{id}` | Fetch one execution/report | `routers/contracts.py` → `get_execution` |
| `POST` | `/api/v1/chat/ask` | Ask a grounded follow-up question | `routers/chat.py` → `services/qa.py` |

Interactive API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## How to Run

### Backend

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python seed.py          # first time only — loads playbook + precedents
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Set `NVIDIA_API_KEY` in `backend/.env` before analyzing contracts.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Vite proxies `/api` to the backend.

---

## Process Flow (Visual)

```mermaid
flowchart TD
    A[User uploads PDF/TXT or pastes text] --> B[FastAPI receives request]
    B --> C{Duplicate contract?}
    C -->|Yes| D[Return cached report]
    C -->|No| E[ingest_node: parse into sections]
    E --> F[Parallel fan-out per section]
    F --> G[extract_node: LLM + precedents]
    F --> H[risk_node: playbook regex matching]
    G --> I[summarize_node: merge + score + summary]
    H --> I
    I --> J[Save report to database]
    J --> K[Frontend displays report tabs]
    K --> L[User asks follow-up questions]
    L --> M[QA service answers from stored clauses/risks]
```

---

## Key Design Decisions

1. **Parallel extraction and risk** — Both run per section at the same time; neither waits on the other. This matches the requirement for concurrent multi-agent analysis.

2. **LLM for extraction, rules for risk** — The LLM finds clause language; risks come from deterministic playbook pattern matching. This keeps risk findings auditable and reproducible.

3. **Deterministic scoring** — Risk matrix, recommendation, and contract status are computed in Python, not by the LLM. The summary only narrates what was already extracted.

4. **Local-first** — SQLite, local embeddings, no cloud vector DB. Suitable for demos and local development; production deployments should use PostgreSQL and managed secrets.

5. **Grounded Q&A** — Follow-up answers come from the stored report, not a fresh read of the contract. This makes responses cross-examinable against the original analysis.

---

## Sample Contracts

The `sample-contracts/` folder contains 15 evaluation contracts plus a focused demo file:

- `sample_vendor_agreement.txt` — quick red-flag demo
- See `sample-contracts/MANIFEST.md` for the full list

Use these to test extraction accuracy, risk detection, and summary quality.
