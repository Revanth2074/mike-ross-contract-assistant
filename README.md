# Mike Ross — Vendor Contract Review Assistant

Mike Ross is a local, multi-agent vendor-contract review application built for the Agentic AI & RAG Capstone (Problem Statement 6). It accepts searchable PDFs or plain text, extracts 15 contract clause categories, checks explicit language against an internal playbook, produces a severity-ranked report, and supports grounded follow-up questions with per-contract conversation memory.

> This project assists contract review; it does not provide legal advice. A qualified reviewer should approve material legal decisions.

## What works

- Native FastAPI backend and React/TypeScript frontend; Docker is not required or included.
- Searchable PDF and `.txt` uploads up to 15 MB, plus pasted contract text.
- LangGraph workflow: sequential ingestion, parallel clause extraction and risk evaluation per section, then sequential summarization.
- Local `BAAI/bge-small-en-v1.5` embeddings with SQL-backed precedent and playbook retrieval.
- NVIDIA Build API as the primary LLM provider, with a configurable NVIDIA model fallback chain.
- SQLite by default for zero-setup local use; PostgreSQL can be selected with `DATABASE_URL`.
- Report tabs for summary, extracted clauses, risk evidence, matrix scores, and recommendation.
- SQL-backed conversation history scoped by contract and thread; explicit previous-question recall returns the exact latest user turn.
- Duplicate file detection: a previously completed report is returned for an identical uploaded contract.

## Correctness guardrails

LLM output is treated as untrusted and validated before it becomes report data:

- Extracted clause spans must map back to the analyzed section; copied precedent text and vague snippets are rejected.
- Playbook rules with literal trigger patterns are always included even if semantic top-k retrieval would omit them.
- A risk is emitted only when its playbook pattern matches the section text. Severity, rationale, rule ID, and evidence come from the matched playbook rule and source section.
- Contract-wide absence rules are handled by the merged clause/absence analysis rather than being guessed from one section.
- Short numbered clauses retain their own section heading so risk citations do not inherit the previous clause's reference.
- The risk banner and contract-status label both account for multiple high-severity findings.
- The executive summary only receives structured metadata, validated clauses, risks, absence flags, and the deterministic risk matrix.
- Provider responses must be valid JSON; malformed responses are retried and provider/model failures proceed through the configured fallback chain.

## Architecture

```text
PDF or text
    |
    v
ingest_node (sequential)
    |
    +--> extract_node per section (parallel, precedent-grounded LLM extraction)
    |
    +--> risk_node per section (parallel, retrieved playbook-pattern evaluation)
    |
    v
summarize_node (sequential structured summary + deterministic scoring)
    |
    v
SQLite/PostgreSQL report, evidence, execution record, and conversation history
```

The graph is assembled in `backend/app/graph/build_graph.py` with LangGraph `Send` fan-out. Extraction and risk tasks are dispatched from the same graph superstep and are merged before summarization. Parallel model work is bounded to respect provider rate limits.

## Repository layout

```text
backend/
  app/
    graph/                 LangGraph state, nodes, and graph assembly
    routers/               contracts, chat, models, and health APIs
    services/              parsing, embeddings, retrieval, LLM, QA, scoring
    config.py              environment-backed settings and model catalog
    database.py            SQLAlchemy engine/session initialization
    domain.py              clause categories and risk dimensions
    models.py              contracts, sections, clauses, risks, executions, chat
    schemas.py             API request/response schemas
    seed_data.py           20 playbook rules and 10 precedent examples
  tests/                   backend regression and correctness tests
  requirements.txt
  seed.py                  initializes embeddings, playbook rules, and precedents
frontend/
  src/
    components/            upload, model selection, report, risk, clause, QA UI
    api.ts                 frontend API client
    types.ts               shared frontend response types
  package.json
sample-contracts/          15-contract evaluation pack plus a focused sample
README.md
```

## Prerequisites

- Python 3.10 or newer
- Node.js 18 or newer and npm
- An NVIDIA Build API key from [build.nvidia.com](https://build.nvidia.com/)
- Internet access on first setup to download Python packages and the local embedding model

No database server, container runtime, or Docker image is needed for the default setup.

## Native setup

Clone and enter the repository:

```bash
git clone https://github.com/Revanth2074/mike-ross-contract-assistant.git
cd mike-ross-contract-assistant
```

### Backend — Windows PowerShell

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `backend/.env` and replace the NVIDIA placeholder with your real key:

```dotenv
NVIDIA_API_KEY=nvapi_your-key-here
```

Never commit `.env`; it is ignored by Git. Then seed and start the API:

```powershell
python seed.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Backend — macOS/Linux

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env and set NVIDIA_API_KEY.
python seed.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The application recognizes 15 clause categories. `seed.py` downloads the embedding model on first use and loads 20 playbook rules plus 10 precedents into the configured database.

### Frontend — separate terminal

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Vite proxies `/api` requests to the backend at `http://localhost:8000`.

## Using the application

1. Choose an NVIDIA model; Llama 3.1 8B is the default.
2. Upload a searchable `.pdf`/`.txt` file or select **Paste text instead**.
3. Review the recommendation, summary, extracted clauses, evidence, and risk matrix.
4. Ask source-specific follow-up questions such as “Why was termination flagged?”
5. Ask “What was my immediately previous question?” to verify exact thread recall.

Try `sample-contracts/sample_vendor_agreement.txt` for a focused red-flag demo or use the 15-file pack described in `sample-contracts/MANIFEST.md` for broader evaluation.

## Configuration

All settings are environment-backed; the complete template is `backend/.env.example`.

| Variable | Default | Purpose |
|---|---|---|
| `NVIDIA_API_KEY` | empty | Required for the default/fallback NVIDIA models |
| `NVIDIA_BASE_URL` | `https://integrate.api.nvidia.com/v1` | NVIDIA OpenAI-compatible endpoint |
| `DEFAULT_MODEL` | `meta/llama-3.1-8b-instruct` | Primary model when the UI does not override it |
| `DEFAULT_FALLBACK_MODELS` | NVIDIA 70B, then Nemotron 49B | Ordered automatic fallback models |
| `DATABASE_URL` | `sqlite:///./mike_ross.db` | SQLAlchemy database URL |
| `EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | Local sentence-transformer model |
| `CORS_ORIGINS` | localhost ports 5173 and 3000 | Allowed browser origins |
| `MAX_UPLOAD_MB` | `15` | Maximum uploaded file size |
| `LOG_LEVEL` | `INFO` | Application log level |

Groq, Gemini, and Mistral credentials/endpoints remain optional alternate-provider configuration. The default model list and fallback chain use NVIDIA Build.

## API reference

FastAPI exposes interactive OpenAPI documentation at [http://localhost:8000/docs](http://localhost:8000/docs) while the backend is running.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Service health check |
| `GET` | `/api/v1/models` | UI model options and fallback order |
| `POST` | `/api/v1/contracts/analyze` | Analyze pasted contract text |
| `POST` | `/api/v1/contracts/analyze-file` | Analyze a searchable PDF or text file |
| `GET` | `/api/v1/contracts/executions` | List up to 50 recent executions |
| `GET` | `/api/v1/contracts/executions/{execution_id}` | Fetch one execution/report |
| `POST` | `/api/v1/chat/ask` | Ask a grounded follow-up question |

## Validation

Run the complete backend regression suite from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

macOS/Linux equivalent:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

The current suite contains 17 tests covering graph concurrency, embeddings, NVIDIA routing, source-span extraction, risk-rule enforcement, semantic/literal retrieval, section citations, recommendation consistency, conversation recall, timestamp compatibility, and schemas.

Build the frontend from `frontend/`:

```bash
npm run build
```

The repaired workflow was also verified in the browser with the synthetic contract used during QA: the final report contained seven source-backed clauses, exactly three expected risks, correct section references, consistent high-risk labels, a grounded contract answer, and exact previous-question recall.

## Known limitations

- Scanned/image-only PDFs need OCR before upload; the parser currently requires an extractable text layer.
- Heading-based section detection has a fixed-size fallback and may need tuning for unusually formatted documents.
- The bundled playbook and precedents are demonstration content, not a substitute for an organization's approved legal standards.
- Absence/policy rules without a literal trigger are reported through contract-wide absence analysis; they are not guessed from individual sections.
- Conversation memory stores the latest 20 messages supplied to the model; explicit previous-question recall is deterministic.
- There is no RAGAS evaluation harness yet. The sample pack is a starting point, but production evaluation should use expert-annotated contracts and measure extraction accuracy, risk precision/recall, and summary faithfulness.
- SQLite is suitable for a local demo. A shared deployment should use PostgreSQL, managed secrets, authentication/authorization, migrations, backups, and operational monitoring.
