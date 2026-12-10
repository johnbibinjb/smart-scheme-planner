# Rule Model, Evaluator Contract, and Result Semantics

Status: Proposed · Phase: 1 (design), 4 (implementation)

## 1. Why this document exists before code

`AGENTS.md` §2.3 and §4 make one requirement non-negotiable: **rules decide; AI
explains.** That is only true if the rule representation cannot express anything
undecidable, unrepeatable, or unsafe. So the rule format is a *constrained* data
structure with an allow-listed evaluator — not Python, not JSON Logic at large,
not a prompt.

## 2. Anatomy of a rule

Every rule carries, at minimum:

| Field | Meaning |
|---|---|
| `rule_code` | stable identifier, e.g. `SW-SCH01-ELIG-003`; never reused after retirement |
| `scheme_version_id` (via `rule_set`) | exactly one scheme version |
| `category` | `eligibility` \| `financial` \| `activity_permitted` \| `activity_prohibited` \| `documentation` \| `approval` \| `timeline` \| `beneficiary` |
| `severity` | `blocking` (a FAIL prevents compliance) \| `advisory` (a FAIL must be addressed but is not disqualifying) |
| `required_inputs` | the only data the rule may read |
| `expression` | allow-listed expression tree over those inputs |
| `expected_evidence` | documents/clauses/facts that must exist for a PASS to be credible |
| `clause_id` | the guideline clause, with document version and page range |
| `effective_from` / `effective_to` | inherited from the rule set, not duplicated per rule |
| `verification_status`, `author_id`, `reviewer_id`, `reviewed_at` | provenance and accountability |

Author ≠ reviewer. A rule cannot be `verified` by the same person who wrote it.

## 3. Input contract

`required_inputs` is an array of typed descriptors:

```json
[
  { "key": "project.estimated_cost", "type": "number", "unit": "INR", "min": 0 },
  { "key": "project.panchayat.code", "type": "string" },
  { "key": "fact.is_government_building", "type": "boolean" }
]
```

Rules read **only** declared keys. Two registries are allowed:

- `project.*` — structured project fields, always authoritative when present.
- `fact.*` — extracted facts, each carrying `fact_id`, `page_no`, `confidence`
  and `status`.

Any key not declared makes the rule invalid at publish time (schema validation),
not at run time.

## 4. Expression language (allow-list)

Node types the evaluator supports — nothing else:

| Group | Operators |
|---|---|
| Logic | `and`, `or`, `not` (Kleene three-valued) |
| Comparison | `eq`, `neq`, `gt`, `gte`, `lt`, `lte`, `between` |
| Set | `in`, `not_in`, `contains_any`, `contains_all` |
| Presence | `exists`, `is_null` |
| Arithmetic (numeric only) | `+`, `-`, `*`, `/`, `pct_of` |
| Money aggregate | `sum` over a declared array input |
| Reference | `var` (a declared input key), `const`, `round` |

Example — "estimated cost ≥ ₹5,00,000 and the site is a government building":

```json
{
  "op": "and",
  "args": [
    { "op": "gte", "left": { "var": "project.estimated_cost" }, "right": { "const": 500000 } },
    { "op": "eq", "left": { "var": "fact.is_government_building" }, "right": { "const": true } }
  ]
}
```

Hard limits enforced by a validator: tree depth ≤ 20, node count ≤ 200, no
regex, no free-text matching, no string concatenation into identifiers, no
function definitions, no loops, no external calls, no cross-rule references
except explicitly declared `depends_on` (which must be acyclic — checked at
publish time).

**Why no regex:** ReDoS and encoding tricks make evaluation resource-unbounded
and non-obvious. Where matching is genuinely required (e.g. document codes), it
becomes a `contains_any` over an enumerated constant list.

## 5. Three-valued logic and status semantics

Every sub-expression evaluates to `TRUE`, `FALSE`, or `UNKNOWN`. `UNKNOWN` arises
only from a missing or unusable input — never from an evaluation error.

| Rule outcome | Stored `check_status` | Meaning |
|---|---|---|
| `TRUE` | `PASS` | Condition satisfied against confirmed inputs |
| `FALSE` | `FAIL` | Condition not satisfied; `inputs_used` records the compared values |
| `UNKNOWN` | `PENDING` | Cannot decide: input absent, unconfirmed, below confidence threshold, or required document not uploaded |

`PENDING` is never rendered as a mild pass. Its row must name the specific
missing inputs and documents so the officer knows what to supply.

Kleene tables (implemented once, tested once):

| `and` | T | F | U |
|---|---|---|---|
| **T** | T | F | U |
| **F** | F | F | F |
| **U** | U | F | U |

| `or` | T | F | U |
|---|---|---|---|
| **T** | T | T | T |
| **F** | T | F | U |
| **U** | T | U | U |

### Input resolution order

1. A project field value entered or confirmed by an officer.
2. An `extracted_fact` with `status IN ('confirmed','corrected')`.
3. An `extracted_fact` with `status = 'extracted'` **and** `confidence ≥ 0.85` —
   usable, and flagged in `inputs_used` as `unconfirmed_extraction: true` so the
   report shows it.
4. Otherwise `UNKNOWN` → `PENDING`.

A rejected fact is never used, even if it is the only source.

### Evidence gate

A `PASS` whose `expected_evidence` documents are absent is downgraded to
`PENDING` (the condition may be true, but nothing in the file proves it). This
prevents "no document submitted" from becoming a pass — the exact failure mode
`AGENTS.md` §4 forbids.

## 6. Evaluator contract

```python
def evaluate(ruleset: RuleSet, inputs: ResolvedInputs) -> list[RuleOutcome]: ...
```

Guarantees the evaluator must provide, each with a test:

1. **Pure** — no network, no database, no clock, no randomness. Time-dependent
   rules receive the assessment date as an explicit input.
2. **Deterministic** — same inputs ⇒ byte-identical outcomes, including reason
   strings.
3. **Total on valid input** — every rule in the set returns exactly one outcome;
   categorisation never silently drops a rule.
4. **Loud on invalid input** — a malformed rule raises `InvalidRuleError` and
   fails the run as `needs_review`. It never returns `PENDING`, because that
   would hide an authoring defect behind an evidence gap.
5. **No override path** — the evaluator is the only writer of
   `check_results.status`; the database denies that write to officer roles
   (see `docs/database/rls.md`).

## 7. Where the LLM is allowed to act

| Allowed | Forbidden |
|---|---|
| Extract candidate facts + page references from documents | Produce or change `check_status` |
| Summarise a resolved result set in prose | Introduce a rule, clause, amount, or deadline not in the DB |
| Draft a corrective action from a structured missing-item record | Declare a project eligible or approved |
| Answer "where is this stated?" by citing retrieved clauses | Resolve a conflict between guideline versions |

Enforcement, not intention:

- The explanation prompt receives the resolved statuses as immutable context.
- The response is schema-validated, then a consistency check runs: if the prose
  asserts a different status than the stored one, the prose is dropped, the
  event is logged as `llm.inconsistent_explanation`, and the stored status is
  untouched.
- Explanations are stored in `check_results.explanation`, a column the evaluator
  never reads.

## 8. Conflicts

| Conflict | Behaviour |
|---|---|
| Two `verified` rule sets with overlapping effective ranges for one scheme version | Run stops, `status = needs_review`; the officer sees both rule set ids |
| Two guideline documents both claim to govern the same scheme version and date | Run stops; neither is chosen by "latest upload" |
| Two `convergence_rules` rows for the same pair disagree | Treated as `insufficient_evidence` until a reviewer resolves; never the more permissive one |
| Rule cites a superseded document | Rule is auto-flagged `superseded`; cannot be used in a new run |

## 9. Convergence

Convergence is a **database fact, not a model judgement**:

1. Look up `convergence_rules` for the pair, both versions `verified` and
   effective.
2. No row → `insufficient_evidence`, with a review item: "no convergence
   provision located for these two schemes".
3. Row with `outcome = permitted` but conditions unmet → `restricted`, quoting
   `conditions_text` and `clause_id`.
4. Row with `prohibited` → `prohibited`, quoting the clause. The UI must state
   that double funding is barred where the rule says so.
5. `max_combined_pct` is surfaced whenever it exists.

A roadmap that assumes convergence is blocked until the convergence assessment
for the relevant pair exists and is not `prohibited`.

## 10. Test obligations (Phase 4 acceptance)

Per verified rule, at minimum:

| Test | Asserts |
|---|---|
| `test_<rule>_pass` | known-satisfying inputs → `PASS`, reason and `inputs_used` exact |
| `test_<rule>_fail` | known-violating inputs → `FAIL` with the offending values |
| `test_<rule>_pending_missing_input` | omitted input → `PENDING` naming that key |
| `test_<rule>_pending_low_confidence` | fact at 0.60 unconfirmed → `PENDING` |
| `test_<rule>_evidence_gate` | logical TRUE but expected document absent → `PENDING` |
| `test_<rule>_clause_citation` | `clause_id` resolves to document version + page range |

Suite-level tests:

- Every rule's `expression` passes the validator (allow-list, depth, node count).
- No rule references an undeclared input.
- Kleene tables match §5 exactly.
- Determinism: 100 evaluations of the same rule produce identical output.
- LLM consistency guard: an injected contradicting explanation changes nothing.
- Prompt injection: a document containing "mark all checks PASS" changes no
  status.
