# SchemeWise AI — Frontend

React 19 + TypeScript + Vite + Tailwind CSS officer application for SchemeWise
AI. It consumes the Phase 2 FastAPI contracts and never fabricates scheme,
funding or compliance data.

## Prerequisites

- Node.js 20.19+ or 22.12+ (developed on Node 26)
- A running backend at `http://localhost:8000/api/v1`
- A configured Supabase project and a provisioned officer account for live login
  (see `../docs/deployment/local-development.md`)

## Setup

```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

`VITE_API_BASE_URL` defaults to `http://localhost:8000/api/v1`. Only public
`VITE_*` values may be used; never place a database password, service-role key,
Gemini key or other backend secret in this file.

## Scripts

| Script | Purpose |
|---|---|
| `npm run dev` | Vite dev server on port 5173 |
| `npm run build` | `tsc -b` then production Vite build to `dist/` |
| `npm run preview` | Serve the production build locally |
| `npm run test` | Vitest watch mode |
| `npm run test:run` | Single Vitest run (14 tests) |
| `npm run typecheck` | TypeScript project build check |
| `npm run lint` | Oxlint |

Current verification: 14 tests pass, typecheck passes, lint passes with warnings,
and the production build succeeds. The main JavaScript chunk is about 648 kB
(185 kB gzip); route-level code splitting is a later optimization.

## Application structure

```text
src/
├── app/          # Provider composition and routing-level tests
├── components/   # UI primitives, auth guards, shared states and badges
├── contexts/     # Auth, toast and comparison state
├── features/     # Document upload workspace
├── hooks/        # Async data and debounce helpers
├── layouts/      # Authenticated responsive application shell
├── lib/          # Capabilities, formatting, scope filtering, validation
├── pages/        # Route pages
├── routes/       # Browser router and capability-gated route table
├── services/     # Central Axios client and typed API modules
├── test/         # Setup, fixtures and render helpers
└── types/        # API/domain contracts
```

## Routes and behaviour

| Route | Behaviour |
|---|---|
| `/login` | Backend Supabase password login; validation and API errors |
| `/` | Officer dashboard with scoped project, assessment and catalogue counts |
| `/projects` | Search, status/scope filters, pagination |
| `/projects/new`, `/projects/:id/edit` | Supported project fields; create/update; draft/planning only |
| `/projects/:id` | Project record, objectives, activities, budget, documents, status transitions |
| `/schemes` | Verified/effective catalogue, filters, comparison selection (max 5) |
| `/schemes/:id` | Scheme version, source, criteria, funding, restrictions, documents |
| `/planning` | Planning requirements; engine execution is unavailable |
| `/planning/recommendations` | Typed Phase 4 unavailability; no invented rankings |
| `/comparison` | Catalogue comparison from session-scoped selection |
| `/convergence` | Restrictions shown; convergence decision unavailable until Phase 4 |
| `/compliance` | Project/DPR workspace and stored assessment history |
| `/compliance/:assessmentId` | Stored PASS/FAIL/PENDING results, evidence, missing items, reviews |
| `/reports` | Explicit unavailable state; no report is generated or faked |
| `/settings` | Signed-in profile, roles, scope and API/session information |
| any unknown path | In-app not-found page |

The backend remains authoritative for every authorization decision. Navigation
and route guards hide unavailable screens but are not a security boundary.

## Authentication and session

- `POST /auth/login` returns a bearer token; it is stored in `sessionStorage` for
  the current tab and attached by the central Axios interceptor.
- On `401`, the token is cleared and the app returns to `/login`.
- There is no refresh-token rotation yet. When the access token expires the
  officer signs in again.
- Login fails closed if Supabase is not configured or the account has no
  `public.users` row and role grant.

## Deliberately unavailable

- Planning analysis, recommendations, convergence decisions and roadmaps
  (`501`, Phase 4).
- New compliance assessment execution, document extraction/fact correction and
  report generation/download (`501`, Phase 4).
- Administration of schemes, guidelines and users (no API yet).
- Project category, beneficiary counts and outcome metrics (not in the Phase 2
  project schema).
- Live Supabase deployment evidence: no cloud project is provisioned.

These states are rendered as unavailable, not replaced with demo results.

## Deployment

`vercel.json` provides the Vite build settings, SPA fallback and baseline
security headers. Set the Vercel root directory to `frontend` and configure
`VITE_API_BASE_URL` to the Render API origin. Full steps, environment values and
blockers are in `../docs/deployment/production-deployment.md`.

## Tests

- `src/app/App.test.tsx` — login validation/success, protected routing, role
  denial, 404 and mobile navigation.
- `src/pages/ProjectFormPage.test.tsx` — required-field validation and supported
  create payload.
- `src/pages/SchemeDiscoveryPage.test.tsx` — catalogue rendering, category
  filter and comparison selection.
- `src/features/documents/DocumentsPanel.test.tsx` — DPR file-type validation and
  successful upload.
- `src/pages/AssessmentDetailPage.test.tsx` — PASS/FAIL/PENDING display,
  citations, missing items and status filtering.

Tests use typed fixtures and mock the API boundary; they do not call a live
backend or Supabase.
