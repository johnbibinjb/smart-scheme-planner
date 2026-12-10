# ADR-0002 — Canonical chunk storage and vector persistence on Render

- **Status:** Proposed
- **Date:** 2026-12-10
- **Phase:** 1 (schema), 4 (behaviour)
- **Affects:** `guideline_clauses`, `document_chunks`, ChromaDB volume, ingestion jobs

## Context

`AGENTS.md` mandates ChromaDB with persistent production storage, and requires
that every generated explanation carries a citation traceable to document
identity, version, page and clause.

Two facts create the problem:

1. ChromaDB persists to a local directory. Render's default filesystem is
   **ephemeral** — a redeploy or restart discards it.
2. A citation must survive any infrastructure change. If the vectors are the
   only copy of the text, losing Chroma loses the evidence base.

## Decision

1. **Postgres is canonical.** `document_chunks` stores the chunk text, its
   `guideline_clause_id`, token count, embedding model and dimension, and a
   unique `vector_id`. Chroma stores only the vector plus metadata
   (`chunk_id`, `scheme_version_id`, `guideline_document_id`, `clause_no`,
   `page_from`, `page_to`, `verification_status`, `effective_from`,
   `effective_to`, `embedding_model`).
2. **Filtering happens in Chroma metadata *and* is re-checked in Postgres.**
   Effective-date and verification filters are passed to the query, and the
   returned `chunk_id`s are re-joined against verified, effective rows. A stale
   index cannot therefore produce a superseded citation.
3. **The index is rebuildable and treated as disposable.** A maintenance script
   re-embeds every `document_chunks` row whose `indexed_at` is NULL or whose
   `embedding_model` differs from the pinned model.
4. **Persistence on Render requires a disk.** A persistent disk is mounted at
   `/var/data/chroma` and `CHROMA_PERSIST_DIRECTORY` points at it. On free tiers
   without disks, the deployment note must say the index is rebuilt on boot
   rather than pretending it is durable.
5. **Embedding model is pinned by name and dimension in the database.** Changing
   it is a migration that re-indexes, because a mixed-dimension collection is a
   silent correctness failure.

## Alternatives rejected

| Alternative | Why rejected |
|---|---|
| ChromaDB as the only store of chunk text | Citations become unverifiable if the volume is lost |
| Supabase pgvector | A defensible choice, but it contradicts the mandated stack; documented here as the fallback if Chroma proves unworkable on the deploy target |
| In-memory vector store | Non-persistent, fails the "persistent production storage" requirement |
| One collection for all documents | Cannot filter by version/effective range at query time without leaking superseded text |

## Consequences

- If Chroma and Postgres disagree about a `vector_id`, the Postgres row is
  correct and the vector is re-created. A missing vector is a retrieval gap, not
  a citation gap.
- Delegating retrieval to `ai/retrieval` means the backend never sees Chroma
  handles — it receives chunk ids and resolves text itself.
- A demo environment without a persistent disk must state clearly that the index
  is rebuilt on each boot.
