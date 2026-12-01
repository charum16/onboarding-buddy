# Onboarding Buddy

**An enterprise-oriented GenAI knowledge assistant for onboarding and workplace documentation.**

Onboarding Buddy turns internal guides and reference documents into a searchable knowledge base. Users can upload supported documents, ask natural-language questions through a lightweight chat interface, and receive answers grounded in retrieved passages with document and page citations.

The project is designed around the following problem statement:

> Build an enterprise GenAI knowledge assistant that ingests structured and unstructured documents, creates an embedding-based knowledge repository, implements a Retrieval-Augmented Generation (RAG) pipeline, and exposes the solution through an API / lightweight application—with citation grounding, prompt optimisation, automated evaluation, guardrails, and observability.

This repository implements the core document-to-RAG workflow and baseline quality controls. The implementation status and current limitations are described transparently below; features that are not implemented should not be inferred from the broader project goal.

## Features

### Knowledge ingestion

- Upload PDF, TXT, and Markdown (`.md`) documents through the Streamlit interface or FastAPI endpoint.
- Extract text from PDF pages and read UTF-8 text files.
- Split content using either fixed-size chunking with overlap or paragraph-based chunking.
- Generate embeddings for chunks and persist document metadata, page numbers, content, and vectors in PostgreSQL with pgvector.

### Retrieval-Augmented Generation

- Convert the user's question into a standalone search query using the conversation context.
- Generate a query embedding using an OpenAI-compatible embedding endpoint.
- Retrieve the top three most similar chunks using cosine distance in pgvector.
- Pass retrieved passages and recent conversation context to an LLM for grounded answer generation.
- Return retrieved source passages with the generated response so the UI can display supporting context.
- Require citations for ordinary factual responses and validate cited document/page pairs against the retrieved chunks.
- Permit a clearly worded document-related abstention when the available context does not contain the answer.

### API and application

- FastAPI backend for document ingestion, conversation management, and question answering.
- Streamlit chat interface for uploading documents, selecting a chunking strategy, managing conversations, asking questions, and viewing retrieved sources.
- Configurable frontend-to-backend connection through `API_BASE_URL`.
- Interactive API documentation through FastAPI's `/docs` endpoint.

### Quality controls

- Input guardrail for basic query validation, including empty and oversized input.
- Output guardrail for response validation, citation presence, citation membership in retrieved sources, and response length.
- Explicit abstentions are allowed without citations; this exception does not disable citation checks for factual answers.
- A small labelled evaluation runner reports retrieval source-hit rate, simple reference-term overlap, and citation rate.
- Basic observability includes request IDs, HTTP status and latency logging, plus RAG-stage timing and retrieved-chunk counts.
- Unit tests cover input validation and output citation/abstention behaviour.

## Architecture

```text
                   ┌──────────────────────────┐
                   │  Streamlit client        │
                   │  client/streamlit_app.py │
                   └────────────┬─────────────┘
                                │ HTTP / JSON + file upload
                                ▼
                   ┌──────────────────────────┐
                   │  FastAPI backend         │
                   │  server/app              │
                   └────────────┬─────────────┘
                                │
                ┌───────────────┴────────────────┐
                │                                │
                ▼                                ▼
     ┌────────────────────┐          ┌─────────────────────┐
     │ Document ingestion │          │ RAG question flow   │
     │ extract → chunk    │          │ rewrite → retrieve  │
     │ → embed → persist  │          │ → generate → verify │
     └─────────┬──────────┘          └──────────┬──────────┘
               │                                │
               └───────────────┬────────────────┘
                               ▼
                   ┌──────────────────────────┐
                   │ PostgreSQL + pgvector    │
                   │ documents + chunk vectors│
                   └──────────────────────────┘

             LLM and embedding calls use configurable
                  OpenAI-compatible API endpoints.
```

### Main technologies

| Layer | Technology |
| --- | --- |
| Frontend | Streamlit |
| Backend API | FastAPI, Uvicorn |
| Database | PostgreSQL, SQLAlchemy async, asyncpg |
| Vector search | pgvector, cosine-distance retrieval |
| Embeddings / generation | Configurable OpenAI-compatible endpoints; Ollama can provide a local OpenAI-compatible endpoint |
| PDF extraction | pypdf |
| Database migrations | Alembic |
| Evaluation / tests | Python evaluation script, pytest |

## Repository structure

```text
onboarding-buddy/
├── client/
│   ├── onboarding_buddy_ui/
│   │   ├── api.py                 # HTTP client for FastAPI
│   │   ├── components.py          # Chat and source components
│   │   └── styles.py              # Streamlit styling
│   ├── streamlit_app.py           # Streamlit entry point
│   └── requirements.txt
│
├── server/
│   ├── app/
│   │   ├── core/                  # Configuration and DB session
│   │   ├── evaluation/            # Baseline RAG evaluation metrics
│   │   ├── guardrails/            # Input and output validation
│   │   ├── ingestor/              # File extraction and chunking
│   │   ├── models/                # SQLAlchemy models
│   │   ├── observability/          # Request middleware and logging
│   │   ├── repository/             # Database operations
│   │   ├── retriever/              # RAG orchestration
│   │   ├── routes/                 # FastAPI endpoints
│   │   └── utils/                  # AI clients and prompts
│   ├── migrations/                 # Alembic migrations
│   ├── scripts/evaluate_rag.py     # Run labelled RAG evaluation
│   ├── tests/                      # Guardrail unit tests
│   ├── .env.example
│   └── requirements.txt
│
└── README.md
```

## Getting started

### Prerequisites

- Python 3.10 or newer.
- PostgreSQL with the pgvector extension available.
- An LLM endpoint compatible with the OpenAI Chat Completions API.
- An embedding endpoint compatible with the OpenAI Embeddings API.
- Git (optional, for cloning the repository).

The LLM and embedding endpoints may be hosted services or locally served models. If using Ollama, its OpenAI-compatible endpoint must be reachable from the machine or hosting environment running the backend.

### 1. Clone the repository

```bash
git clone <your-repository-url>
cd onboarding-buddy
```

### 2. Configure the backend

```bash
cd server
python -m venv .venv
```

Activate the environment:

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create the backend environment file from the example:

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

Set the following values in `server/.env`:

```dotenv
# LLM provider
LLM_BASE_URL=https://your-llm-provider.example/v1
LLM_API_KEY=your-llm-api-key
LLM_MODEL_NAME=your-chat-model

# Embedding provider
EMBEDDER_BASE_URL=http://localhost:11434/v1
EMBEDDER_API_KEY=ollama
EMBEDDER_MODEL_NAME=qwen3-embedding:4b

# PostgreSQL connection string
DATABASE_URL=postgresql://username:password@host:5432/database?sslmode=require

# Chunking configuration
CHUNK_SIZE=800
CHUNK_OVERLAP=100
DEFAULT_CHUNK_STRATEGY=fixed_size
```

Use the actual URLs, credentials, and model names for your environment. The values above are examples, not working credentials. Keep `.env` out of version control.

**Embedding compatibility matters:** the current database model stores vectors with 1560 dimensions. The embedding provider must return a compatible vector, and the same embedding model/configuration must be used when indexing documents and embedding user queries. Changing the embedding model or vector dimensions may require re-embedding existing documents and updating the database schema.

### 3. Prepare the database

Create a PostgreSQL database and ensure pgvector is installed/enabled. Apply the repository's Alembic migrations from the `server/` directory:

```bash
alembic upgrade head
```

The database URL in `server/.env` must point to this database. If your database provider requires SSL, retain the appropriate SSL configuration in the connection URL.

### 4. Start the backend

From the `server/` directory:

```bash
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
```

Or use the module entry point:

```bash
python -m app.main
```

The API will be available at `http://localhost:8080`. Open `http://localhost:8080/docs` to inspect and try the endpoints.

### 5. Start the Streamlit frontend

Open a second terminal:

```bash
cd client
python -m venv .venv
```

Activate the environment using the relevant command above, then install and run:

```bash
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

By default, the client connects to `http://localhost:8080`. To point it to another backend, set `API_BASE_URL` as an environment variable or in Streamlit secrets:

```toml
API_BASE_URL = "https://your-hosted-backend.example"
```

For Streamlit Community Cloud, add this value under the app's **Settings → Secrets**. The backend must be publicly reachable over HTTPS, and it must have its own database and AI-provider environment variables configured. A hosted backend cannot access an Ollama process running only on your personal laptop via `localhost`.

## Supported document formats and chunking

| Format | Support | Notes |
| --- | --- | --- |
| PDF | Yes | Text is extracted page by page; scanned/image-only PDFs need OCR, which is not currently included. |
| TXT | Yes | Read as UTF-8 text. |
| Markdown | Yes | Read as UTF-8 text. |
| CSV / JSON / spreadsheets | Not currently implemented | Structured-data ingestion is part of the broader project goal, but is not supported by the current upload pipeline. |

Available chunking strategies:

- `fixed_size`: splits text into configured character-length windows with overlap.
- `paragraph`: groups paragraphs while respecting the configured chunk-size limit.

Page numbers are retained with chunks so retrieved passages can be cited back to their source page. For TXT and Markdown files, the content is treated as a single page by the current ingestion implementation.

## API overview

The FastAPI application exposes these main routes:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/documents?strategy=fixed_size` | Upload and index a PDF, TXT, or Markdown file. |
| `POST` | `/conversations` | Create a conversation. |
| `GET` | `/conversations` | List conversations. |
| `GET` | `/conversations/{conversation_id}` | Retrieve a conversation. |
| `DELETE` | `/conversations/{conversation_id}` | Delete a conversation. |
| `GET` | `/conversations/{convo_id}/messages` | Retrieve stored assistant responses. |
| `POST` | `/conversations/{convo_id}/messages` | Ask a question and receive an answer with retrieved chunks. |

Interactive API documentation: `/docs`.

## Evaluation

The baseline evaluator sends each test question to a running backend, inspects the returned answer and retrieved chunks, and reports:

- **Retrieval hit rate:** fraction of cases where the expected source filename appears among retrieved chunks.
- **Reference-term rate:** fraction of cases where at least one sufficiently long term from the expected answer appears in the generated answer. This is a simple lexical check, not semantic answer accuracy.
- **Citation rate:** fraction of answers containing a citation-shaped string. This does not independently prove that the cited passage supports the answer.

Create a dataset named `server/evaluation_dataset.jsonl`, with one JSON object per line:

```json
{"question":"What is the process for requesting access?","expected_answer":"request access","expected_source":"it-guide.pdf"}
{"question":"Where is the team handbook located?","expected_answer":"team handbook","expected_source":"employee-handbook.pdf"}
```

Use source filenames and expected answers that match documents actually indexed in the database. Do not use the example questions as evidence that those documents exist in your database.

With the backend running and the target database populated, run from `server/`:

```bash
python -m scripts.evaluate_rag --dataset evaluation_dataset.jsonl
```

The script creates temporary conversations and deletes them after each case. Prefer a test database when running evaluations. Do not put confidential employee information in the evaluation dataset.

## Tests

Install pytest in the backend environment if it is not already installed:

```bash
python -m pip install pytest
```

Run the tests from `server/`:

```bash
python -m pytest -v
```

The guardrail tests cover basic input validation, citation acceptance/rejection, and abstention handling. Passing unit tests does not replace end-to-end testing against documents that are actually indexed in the database.

## Configuration and deployment notes

- `server/.env` configures the backend's database, LLM, embedding provider, and chunking settings.
- `client/.streamlit/secrets.toml` or Streamlit Community Cloud **Secrets** configures the frontend's `API_BASE_URL`.
- Keep secrets out of source control. Commit `.env.example`, not `.env`.
- When deploying the backend, configure its environment variables in the hosting provider's secret/environment settings.
- Ensure the hosted backend can reach PostgreSQL and both AI endpoints. `localhost` on a hosted server refers to that server/container, not your development computer.
- Configure CORS only if the deployment architecture requires browser-origin cross-origin requests. The current Streamlit Python client makes server-side HTTP requests to the API.

## Current scope and limitations

The project statement describes a broader enterprise assistant. The current implementation is a working baseline rather than a complete enterprise production platform.

- **Structured data:** CSV, JSON, database tables, and spreadsheet ingestion are not implemented; current uploads are PDF, TXT, and Markdown.
- **Prompt optimisation:** the pipeline includes query rephrasing and answer-generation prompt templates. It does not include a systematic prompt-optimisation or experiment framework.
- **Evaluation:** the included evaluator provides source-hit, lexical reference-term, and citation-presence metrics. It does not calculate semantic faithfulness, answer relevance, or a calibrated LLM-judge score.
- **Guardrails:** the controls perform basic input validation and output/citation checks. They are not comprehensive prompt-injection detection, content moderation, tenant isolation, or authorization controls. Citation membership confirms that a source/page was retrieved; it does not prove semantic entailment.
- **Observability:** request IDs, request status/latency, and RAG-stage timing are logged. Distributed tracing, metrics dashboards, alerting, and OpenTelemetry/Prometheus export are not included.
- **Authentication and access control:** production-grade user authentication, role-based permissions, and tenant-level data isolation are not included in the current baseline.
- **Conversation history:** the current API persists generated assistant responses, but does not persist the user prompt with an explicit sender/role field. The Streamlit client therefore keeps user turns in session state; conversation display after refresh may not reconstruct the full exchange.
- **Document management:** document upload is implemented, but a complete document inventory/delete UI and document lifecycle management are not currently exposed.
- **OCR and multimodal parsing:** scanned PDFs, images, tables, and other non-text document content are not extracted by the current ingestion pipeline.

These limitations are documented to distinguish implemented capabilities from potential future work.

## Future improvements

- Add structured-data ingestion for CSV, JSON, and tabular sources.
- Add OCR and richer document parsing for scanned and layout-heavy files.
- Introduce semantic evaluation for faithfulness, answer relevance, and context precision/recall, with human-reviewed test cases.
- Add prompt/version experiments and retrieval tuning against a stable evaluation set.
- Extend security with authentication, authorization, tenant isolation, upload validation, and robust prompt-injection defenses.
- Add document inventory, deletion, and re-indexing workflows.
- Add distributed tracing, metrics export, dashboards, and alerting for production operations.

---

*Onboarding Buddy — a grounded knowledge assistant for workplace onboarding.*
