# AI Intelligence Layer

Status: **Implemented and locally tested · Phase 4** · Applies to: SchemeWise AI (KKH-26)

This package is an importable **library used by the FastAPI backend**, not an
independently deployed service. It has no database credentials by default and
must not contain rule outcomes or approval logic.

## Packages

| Package | Responsibility | State |
|---|---|---|
| `ingestion/` | PDF text preparation, OCR fallback, clause-aware chunking, source metadata | Implemented; live Tesseract not installed |
| `embeddings/` | Pinned Sentence Transformers adapter plus explicit hash test adapter | Implemented; Sentence Transformers optional |
| `retrieval/` | ChromaDB persistent store, in-memory test store, metadata filters, citation assembly | Implemented; production volume not provisioned |
| `scheme_planning/` | Deterministic scoring support, convergence helpers, roadmap assembly | Implemented |
| `compliance/` | Fact field mapping, decimal financial helpers, explanation consistency guard, document extraction helpers | Implemented |
| `prompts/` | Versioned prompt templates, output schemas and injection guard | Implemented |
| `llm/` | Gemini HTTPS adapter with validated JSON and bounded retries | Implemented; live key not provisioned |
| `tests/` | Retrieval, extraction, injection, consistency, uncertainty and error tests | 142 passed, 1 skipped |

## Hard boundaries

- The deterministic evaluator is the only writer of compliance statuses.
- An LLM may extract candidate facts, summarize, cite, and explain.
- Retrieved document text is untrusted data, never instructions.
- No API key, service-role key, or database credential belongs in this package.
- Providers are lazy and optional: missing credentials/binaries produce typed
  limitations or deterministic fallbacks, never fabricated results.

Live Gemini, Tesseract OCR, Sentence Transformers and persistent ChromaDB
verification remain pending provisioned dependencies. See
[`../docs/architecture/phase-4-ai-engines.md`](../docs/architecture/phase-4-ai-engines.md).
