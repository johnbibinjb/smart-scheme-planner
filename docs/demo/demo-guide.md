# Hackathon Demonstration Guide

Audience: DRDA / government officers and hackathon judges.
Duration: 10–12 minutes. Goal: show traceable decision support, not an approval
system or a marketing site.

> Everything shown in this demo is **synthetic test data** labelled
> `[SYNTHETIC]` unless a verified official source has been loaded through the
> data-authority process. Never present synthetic schemes, guidelines, rules or
> amounts as government information.

## 1. Before the demo

### Environment

- [ ] Backend running (`uvicorn app.main:app`) with PostgreSQL and local/Supabase
      storage. `GET /api/v1/health` returns `200`.
- [ ] Frontend running or deployed, pointed at the backend through
      `VITE_API_BASE_URL`.
- [ ] A Supabase project exists and the demo officer is provisioned in Supabase
      Auth and mirrored in `public.users` with a scoped role. **There is no
      local password bypass.** If Supabase is unavailable, use the fallback in
      §5.
- [ ] Seeded synthetic geography and schemes are present
      (`migrations.runner up` then `migrations.seed --env development` with
      `APP_ENV=development`; the seed refuses production).
- [ ] A synthetic text-layer PDF DPR and technical estimate are ready on the
      desktop (one page each is enough).
- [ ] Optional AI: configure `GEMINI_API_KEY`, the embedding model and Chroma
      with
      `AI_EMBEDDING_BACKEND=sentence_transformers`, `AI_VECTOR_STORE_BACKEND=chroma`.
      For a credential-free development demo use the explicit labelled
      fallback:
      `AI_EMBEDDING_BACKEND=hash`, `AI_ALLOW_HASH_EMBEDDINGS=true`,
      `AI_VECTOR_STORE_BACKEND=memory`. Do **not** claim this is semantic
      retrieval.

### Data labelling check

- [ ] Every scheme name, guideline title and rule shown carries `[SYNTHETIC]`
      or a verified source reference.
- [ ] No real beneficiary, Aadhaar or personal data is in the demo documents.

## 2. Demo script (Workflow A — Find the right scheme)

| # | Screen / action | Talking point |
|---|---|---|
| 1 | Sign in as the synthetic district officer | Supabase password grant verified by the backend; role and scope loaded from the database; token never contains permissions |
| 2 | Dashboard | Scoped counts and recent work; no hidden admin functions |
| 3 | Create a synthetic project (e.g. “Solar rooftop on synthetic panchayat buildings”, cost ₹7,50,000, district/block/panchayat) | Human enters requirements; no project data is invented |
| 4 | Scheme discovery | Only verified, effective versions appear; superseded Scheme A v1 is absent; synthetic labels visible |
| 5 | Run recommendation | Show ranked candidates, relevance score **and** the explicit note that relevance is not eligibility; show exclusions only for deterministic FAIL; show citations or the typed retrieval-unavailable warning |
| 6 | Compare two schemes | Side-by-side eligibility, funding, permitted activities, restrictions and documents; empty groups say missing data, not absent requirement |
| 7 | Assess convergence | Outcome comes from a verified rule, not the LLM; show `permitted`/`prohibited`/`insufficient_evidence`, rule ID and citation |
| 8 | Build roadmap | Draft stages, authorities, dependencies and target days; blocked when convergence is prohibited; never labelled approved |

Key line: *“Rules decide; AI explains. A missing rule produces
`insufficient_evidence`, not a guess.”*

## 3. Demo script (Workflow B — Check project rules)

| # | Screen / action | Talking point |
|---|---|---|
| 9 | Open the project → Documents | Upload the synthetic DPR (PDF) and estimate; show rejection of a non-PDF if time permits |
| 10 | Extract the DPR | PyMuPDF reads the text layer; page references are shown. If a scanned page has no text layer, OCR is attempted only when Tesseract is installed; otherwise a typed limitation appears |
| 11 | Review extracted facts | Confirm/correct a value; a correction creates a new fact and rejects the original, preserving the audit trail |
| 12 | Run compliance assessment | Deterministic rules produce `PASS` / `FAIL` / `PENDING`; missing project data yields `PENDING` with a corrective action, never a pass |
| 13 | Fix the missing field and rerun | Previously `PENDING` check becomes `PASS`; evidence sufficiency updates |
| 14 | Record officer review | Officer may disagree; the deterministic result is not overwritten |
| 15 | Generate report | Draft JSON snapshot with rule set, citations, missing items and checksum; show that an auditor role cannot generate it |

Key line: *“The application supports the officer’s judgement. It does not issue
approvals.”*

## 4. Fallback scenarios

### A. No Gemini API key or Gemini is down

- Continue the demo. Planning explanations use the deterministic relevance note;
  fact extraction uses the deterministic heuristic.
- Show the typed limitation/warning on screen and explain that the LLM only
  extracts and explains; it never sets compliance results.
- Do not invent explanations to fill the gap.

### B. No embedding model / Chroma unavailable

- Recommendation still ranks verified candidates using deterministic project and
  scheme data; citations are empty and the screen shows the explicit guideline
  retrieval warning.
- Alternatively run the development fallback (`hash` embeddings,
  `memory` store) clearly labelled as non-semantic test mode.
- If a guideline is indexed, show its citation; otherwise say retrieval is not
  configured.

### C. No Tesseract (scanned PDF)

- Use the prepared text-layer PDF for the main flow.
- If asked about scans: explain that OCR is a typed optional dependency; the
  endpoint reports that scanned pages cannot be read instead of inventing text.
  Show `backend/Dockerfile` as the OCR deployment path.

### D. Supabase / network unavailable

- The UI fails closed with an actionable error; there is no local login bypass.
- Fallback: run the API-level end-to-end tests against the local database and
  show the two complete workflows passing:

  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m pytest tests/test_17_phase5_e2e.py -v
  ```

  Then open `http://localhost:8000/docs` to show the 29-path OpenAPI contract.
- Keep a local backup environment (local PostgreSQL + local storage) on the
  demo machine so only Supabase Auth needs network access.

### E. Long-running request or slow network

- The frontend gives planning/assessment 90 s, uploads 120 s and extraction
  180 s; extraction returns typed warnings rather than hanging forever.
- Wait for the request; if it fails, check `/api/v1/health`, the request ID and
  the backend log. Retry once; do not repeatedly resubmit.

### F. Report/export expectation

- Report export is a stored draft JSON snapshot with a checksum. PDF/DOCX export
  is not implemented; say so rather than implying otherwise.

## 5. After the demo

- Do not commit demo data, `.env` files, tokens or uploaded documents.
- Stop the local database with:
  `python scripts/dev_db.py --stop` (from `backend/`, using the venv).
- Record any failure with its request ID and UTC time for the issue log.

## 6. FAQ for judges

| Question | Answer |
|---|---|
| Does the AI approve schemes? | No. Deterministic, versioned rules produce outcomes; AI extracts, retrieves and explains with citations |
| What if a required fact is missing? | `PENDING` with a missing item and corrective action; never an assumed pass |
| Can schemes be combined? | Only when a verified convergence rule permits the pair and funding split; otherwise restricted/prohibited/insufficient evidence |
| Is data traceable? | Every recommendation/check stores project inputs, scheme version, rule set, guideline version, clause/page and audit events |
| Is it production-ready? | Not yet: live Supabase/Gemini/OCR/embeddings, persistent Chroma and an official corpus remain to be provisioned and verified |
