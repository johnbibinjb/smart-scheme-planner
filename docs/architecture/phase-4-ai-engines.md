# Phase 4 — AI Engines Implementation Record

Status: Implemented and tested against synthetic fixtures · Date: 2026-12-14
Applies to: SchemeWise AI (KKH-26)
Companions: [`engine-architecture.md`](engine-architecture.md),
[`../business-rules/rule-model.md`](../business-rules/rule-model.md),
[`../deployment/local-development.md`](../deployment/local-development.md)

This record explains how the Phase 4 engines map to the approved design. It
records what is verified locally and what still depends on unprovisioned
external services. It does not change the design boundaries in
`engine-architecture.md`.

## 1. Package layout

| Location | Responsibility |
|---|---|
| `ai/config.py` | Typed AI configuration and fail-closed checks |
| `ai/errors.py` | Typed unavailability, extraction and model errors |
| `ai/text.py` | Text normalisation and instruction-like content detection |
| `ai/ingestion/pdf.py` | PyMuPDF text extraction with Tesseract fallback for scanned pages |
| `ai/ingestion/chunking.py` | Structure-aware chunking that preserves page/clause metadata |
| `ai/ingestion/images.py` | Image validation and OCR helpers |
| `ai/embeddings/` | Embedder protocol, Sentence Transformers adapter, deterministic hash test adapter |
| `ai/retrieval/` | ChromaDB persistent store adapter, in-memory test store, metadata-filtered retrieval service |
| `ai/llm/gemini.py` | Direct HTTPS Gemini client with structured JSON parsing, bounded retries and timeouts |
| `ai/prompts/templates.py` | Versioned prompt templates and injection-guard instructions |
| `ai/compliance/` | Fact field mapping, decimal financial helpers, explanation consistency checks, document extraction helpers |
| `ai/scheme_planning/` | Deterministic scoring, convergence lookup helpers, roadmap assembly |
| `backend/app/services/planning.py` | Engine A orchestration and persistence |
| `backend/app/services/assessment_engine.py` | Engine B orchestration, officer review and report generation |
| `backend/app/services/document_intelligence.py` | Document pages, fact candidates, officer review/correction and guideline indexing |
| `backend/app/services/ai_runtime.py` | Lazy construction of embedder, vector store and Gemini client from settings |

The AI packages are independent of FastAPI and SQLAlchemy. The backend adapters
own database sessions, RLS write contexts, persistence and API contracts.

## 2. Engine boundary

- **Rules decide.** `backend/app/rules/evaluator.py` remains the only writer of
  `check_results.status`. Planning and assessment services invoke it; the AI
  layer never returns a compliance verdict.
- **AI extracts and explains.** Gemini responses are validated against typed
  schemas. Explanations are checked against stored statuses and replaced with a
  deterministic explanation when inconsistent or unavailable.
- **Uncertainty is explicit.** A missing verified rule, version pair, fact,
  document or citation produces `PENDING` / `insufficient_evidence` /
  `needs_review` or a limitation warning. It never becomes an assumed pass.
- **Retrieval is evidence only.** ChromaDB similarity is not eligibility.
  Retrieval filters on verified metadata, effective dates and the configured
  minimum score; citations carry document, version, clause, page and synthetic
  flags.
- **Prompt injection is data.** Retrieved guideline text and document text are
  treated as untrusted. Instruction-like content is detected and surfaced as a
  warning; it cannot alter a rule status.

## 3. API surface added or completed

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/planning/analyze` | Analyse stored project requirements |
| `POST` | `/api/v1/planning/recommend` | Rank current verified schemes with exclusions and citations |
| `POST` | `/api/v1/planning/compare` | Store a project-scoped comparison |
| `POST` | `/api/v1/planning/convergence` | Assess an exact scheme-version pair against verified convergence rules |
| `POST` | `/api/v1/planning/roadmap` | Assemble a draft roadmap from recorded stages |
| `POST` | `/api/v1/compliance/assess` | Run deterministic rule evaluation and store results |
| `POST` | `/api/v1/compliance/assessments/{id}/reviews` | Record officer review without rewriting results |
| `GET` | `/api/v1/compliance/assessments/{id}/report` | Generate an immutable draft report snapshot |
| `POST` | `/api/v1/documents/{id}/extract` | Extract pages and candidate facts from a project document |
| `GET` | `/api/v1/documents/{id}/pages` | List stored extraction pages |
| `GET` | `/api/v1/projects/{id}/facts` | List extracted facts with review state |
| `POST` | `/api/v1/facts/{id}/review` | Confirm, reject or correct a fact |
| `POST` | `/api/v1/guidelines/{id}/index` | Index verified guideline clauses/chunks into the vector store |

Planning responses include `scheme_id` on recommendations and comparison items so
the UI can link back to the verified catalogue. Fact correction inserts a new
`corrected` fact and rejects the original because the database grants only
review metadata updates; the machine-extracted value remains in the audit trail.

## 4. Configuration

See [`backend/.env.example`](../../backend/.env.example) for names and safe
placeholders. Main Phase 4 variables:

- `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`,
  `GEMINI_MAX_RETRIES`, `GEMINI_MAX_OUTPUT_TOKENS`.
- `AI_EMBEDDING_BACKEND`, `AI_EMBEDDING_MODEL`, `AI_EMBEDDING_DIMENSION`,
  `AI_EMBEDDING_BATCH_SIZE`.
- `AI_VECTOR_STORE_BACKEND`, `AI_ALLOW_HASH_EMBEDDINGS`,
  `CHROMA_PERSIST_DIRECTORY`, `CHROMA_COLLECTION`.
- `AI_RETRIEVAL_TOP_K`, `AI_RETRIEVAL_MIN_SCORE`, `AI_CHUNK_CHARS`,
  `AI_CHUNK_OVERLAP_CHARS`.
- `AI_OCR_ENABLED`, `AI_OCR_LANGUAGES`, `TESSERACT_COMMAND`,
  `AI_MAX_PDF_PAGES`, `AI_MAX_PAGE_CHARACTERS`.

Production validation requires `AI_EMBEDDING_BACKEND=sentence_transformers`,
`AI_ALLOW_HASH_EMBEDDINGS=false` and `AI_VECTOR_STORE_BACKEND=chroma`.

Development and tests may run without Gemini, Tesseract, Chroma or Sentence
Transformers because adapters are lazy and optional. Deterministic hash
embeddings with the in-memory store are allowed only for development/test and
must be explicitly enabled.

## 5. Verification actually performed

| Check | Result |
|---|---|
| AI unit suite (`pytest -q ai/tests`) | **142 passed, 1 skipped**; the skip is the optional Sentence Transformers test because the package/model is not installed |
| Backend suite (`pytest -q`) | **171 passed**, including 21 engine API tests and 10 intelligence API tests |
| Backend Ruff (`ruff check app tests`) | Passed |
| AI Ruff (`ruff check ai`) | Passed |
| Frontend suite (`npm run test:run`) | **22 passed** across 9 files |
| Frontend typecheck (`npm run typecheck`) | Passed |
| Frontend lint (`npm run lint`) | Exits 0 with pre-existing warnings |
| Frontend build (`npm run build`) | Passed |
| OpenAPI | 29 paths / 34 operations |

The tests cover PDF text extraction and scanned-page OCR behavior with stubs,
chunking metadata, embeddings, retrieval filtering, citations, matching and
exclusion, convergence outcomes, roadmap blocking, deterministic rules,
financial decimal calculations, missing documents, Gemini response validation
and timeout/retry handling, explanation consistency, officer fact correction,
documentation upload/extraction paths, report immutability and insufficient
evidence handling.

All scheme, guideline and rule fixtures are explicitly marked synthetic. They
are not real government schemes and are never presented as verified official
data.

## 6. Not yet verified / limitations

- **No live Gemini call** was made: no API key is provisioned. The client is
  unit-tested with fakes for validated output, retries, timeouts and
  deterministic fallback.
- **No live Tesseract OCR** was run: the binary is not installed. OCR failure
  paths and text-layer extraction are tested; scanned PDF OCR requires the
  binary on the host/Render image.
- **No live Sentence Transformers embeddings** were run: the package/model is
  not installed in the working virtualenv.
- **No persistent ChromaDB production volume** was provisioned or smoke-tested
  across restarts. The adapter and in-memory test store are tested; ADR-0002
  remains Proposed for production persistence.
- **No official scheme/guideline corpus or verified rule sets** are loaded.
  Seeded data is synthetic and does not include `DocumentChunk` rows in API
  planning fixtures, so API retrieval returns citation warnings.
- **No cloud Supabase/Vercel/Render environment** exists; authentication,
  storage and deployment remain unverified live.
- Report export is a JSON snapshot download; PDF/DOCX export is not implemented.
- There is no background worker consuming `processing_jobs`.

These are integration/provisioning gaps, not silent assumptions. Until they are
closed, Phase 4 is verified locally against synthetic controlled cases and is not
production-ready.
