# Scheme Data Authority and Verification Policy

Status: Proposed · Phase: 1 · Applies to: every row in the scheme catalogue

## 1. The problem this policy solves

`AGENTS.md` §2.1 forbids inventing schemes, eligibility conditions, funding
amounts, clauses and deadlines. It is equally clear (§2.4) that missing evidence
must produce `PENDING`, not a guess. A hackathon build therefore faces a real
tension: the product is only meaningful with scheme data, and no official
guidelines have been provided to the team yet.

This document resolves that tension **by process**, without inventing a single
government fact. It defines how unverified data is admitted, how it is labelled,
and what it takes to become usable in a production assessment.

## 2. Data tiers

| Tier | Origin | Who may create | Visible in production views | Usable in an assessment |
|---|---|---|---|---|
| **T0 — Synthetic** | Written by the team for development | developers | **No** — excluded by `is_synthetic` flag and a dev-only environment guard | Only in tests, labelled in every row |
| **T1 — Provisional** | Public official source (department portal, published guideline PDF, G.O.) with URL + checksum + retrieval date | any authenticated officer with catalogue edit right | Yes, with a persistent "Provisional — not yet verified by DRDA" banner | **No** — retrieval and rule resolution filter to `verified` only |
| **T2 — Verified** | T1 + human confirmation of title, dates, amounts, clauses by an authorised reviewer | reviewer only | Yes | Yes |

`scheme_versions.verification_status` and `guideline_documents.verification_status`
carry the tier. `document_chunks` inherits it at index time and it is re-checked
at query time (ADR-0002).

Rules:

1. **No T0 row may reach a production view.** Synthetic data is quarantined by a
   `synthetic_*` flag plus an environment check in the seed script; the frontend
   never receives it because the API excludes it unless `APP_ENV=development`.
2. **No T1 row can produce a `PASS`.** Engine B refuses to run against an
   unverified rule set; Engine A may display T1 schemes as *candidates to
   investigate*, explicitly labelled, never as recommendations with a score.
3. **Verification is a named act.** `verified_by` and `verified_at` are
   mandatory, and the reviewer must not be the author (`rules`, `rule_sets`) —
   mirroring the four-eyes principle already used in government sanction
   workflows.

## 3. What "verified" means, precisely

A reviewer has checked, against the source document:

- Scheme title, sponsoring department, level (central / state).
- Effective dates of the version, and that it is not superseded.
- Every clause citation: page number and clause number match the PDF.
- Funding pattern and ceilings as printed (no rounding, no inference).
- Required documents and authorities as listed.
- That nothing was added from memory, a news article, or an AI summary.

An AI-generated summary may **help** a reviewer find the relevant page. It is
never the artefact that gets verified.

## 4. No-source situations

If a condition is known to exist but the exact clause cannot be located:

- Create the `eligibility_criteria` row with `rule_id = NULL`,
  `verification_status = 'pending_verification'`.
- The UI shows it as a **manual check** — the officer records a judgement with a
  note and evidence reference, recorded in `officer_reviews`.
- It never becomes a `PASS` produced by the engine.

If a scheme's funding amount is quoted differently in two places in the same
document, **both** are recorded with their page numbers and the conflict is
raised for review. The system does not pick a favourite.

## 5. Retrieval rules that enforce the policy

1. Candidate retrieval filters on `verification_status = 'verified'` and
   `effective_from <= as_on_date < coalesce(effective_to, 'infinity')`.
2. Historical comparison is a separate, explicitly requested mode that renders
   the document's status banner on every screen.
3. A superseded document may be cited in a report **only** as "previously in
   force", never as the current basis.
4. If retrieval returns nothing above the relevance threshold, the response is
   `INSUFFICIENT_EVIDENCE` plus the queries attempted — not the nearest
   plausible clause.

## 6. Language

Source documents may be in English or Tamil. Until Tamil text handling is
tested end to end (tokenisation, embedding quality, OCR accuracy), the UI must
state which language a citation was extracted from, and Tamil-language citations
are displayed as verbatim text plus the original page image/bbox where available.
Machine translation of a clause is never used as the authoritative quote.

## 7. Demo and hackathon behaviour

For a judged demonstration the honest presentation is:

- A banner: **"Catalogue status: N schemes verified, M provisional. Provisional
  entries cannot produce compliance results."**
- Engine A demonstrated on provisional data with the label visible.
- Engine B demonstrated on a scheme whose rule set is explicitly marked as a
  **test fixture derived from a real guideline, verified for the demo by the
  team, not by DRDA** — with that sentence in the report footer.

This is slower to demo than fake authority, and it is the only version that
survives a judge asking "where does this clause come from?".

## 8. Audit and change control

- Every change to a T1/T2 row writes an `audit_events` record (before/after,
  actor, request id).
- Retiring a scheme version is `verification_status = 'superseded'`, never a
  delete; assessments that referenced it remain valid and reproducible.
- A review queue lists: rules with `rule_id IS NULL` criteria, documents with a
  NULL effective date, pairwise scheme combinations with no `convergence_rules`
  row, and any `needs_review` run.

## 9. Open item requiring an owner outside this repository

The policy is only enforceable once DRDA names:

1. the officer(s) authorised to verify scheme versions and rule sets, and
2. the reference copy of each guideline (which portal, which version, which
   date).

Until then, every catalogue row is T1 at best, and the application must say so
on screen.
