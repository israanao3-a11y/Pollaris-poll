# Polaris Backend — Progress Tracker

## Status Overview
- **Session 1 (Foundation, Models, Auth, Surveys/Questions, Voting)**: DONE (25 tests)
- **Session 2 — Phase 1 (Analytics Service & Results)**: DONE
- **Session 2 — Phase 2 (Consensus & Polarization)**: DONE
- **Session 2 — Phase 3 (Opinion Battle)**: DONE
- **Session 2 — Phase 4 (Waves & Opinion Evolution)**: DONE
- **Session 2 — Phase 5 (Decision Passport & PDF)**: DONE
- **Session 2 — Phase 6 (Platform Overview & Public Stats)**: DONE
- **Frontend & Phase 0 Backend Additions**: DONE (40 backend tests, 11 frontend tests, production build & 5 E2E journeys verified)
- **QA, Demo Seed, Security Audit & French Documentation**: DONE (45 backend tests, 11 frontend tests, Vite production build, E2E smoke check, `README.md` + 7 `docs/` guides)

## Schema Changes
- **Phase 0**: Added `Survey.published_at` and `ActivityEvent` (`user_id`, `type`, `survey_id`, `created_at`) logged on survey publish, survey close, response received, and decision passport generation. Extended `GET /api/stats/overview` with `engagement_rate`, `votes_change_week_pct`, `votes_per_weekday`, and `recent_activity`.

## Done
- **Session 1**: App factory, 7 models with constraints/indexes, JWT auth + blocklist, surveys & questions CRUD, voting engine.
- **Session 2 — Phase 1 (`analytics_service.py`)**: `GET /api/surveys/<id>/results` (bipolar stats + 10-bin histogram + exact midpoint center distribution, choice ties, ranking priority order, open-ended anonymized answers + FR/EN stopword keywords, daily participation, blind & private enforcement).
- **Session 2 — Phase 2 (`consensus_service.py`)**: `GET /api/surveys/<id>/consensus` (`100 * (1 - 2 * pstdev)` on normalized `[0, 1]` values, high >= 75 / moderate 50..74 / low < 50, Sarle's Bimodality Coefficient + two-cluster split polarization indicator gated at `n >= 30`).
- **Session 2 — Phase 3 (`battle_service.py`)**: `GET /api/surveys/<id>/battle?question_id=<id>` (Side A `< midpoint` vs Side B `> midpoint`, shares, means, std devs, newest-first paginated anonymized explanations, strongest side with tie/close-call flags).
- **Session 2 — Phase 4 (`evolution_service.py`)**: `POST /api/surveys/<id>/waves` and `GET /api/surveys/<id>/evolution` (wave cloning under root, chronological ordering, compatible question matching by position/type/text/scale, excluded reasons, consecutive wave deltas, participation evolution).
- **Session 2 — Phase 5 (`passport_service.py`)**: `GET /api/surveys/<id>/decision-passport` (JSON summary + `?format=pdf` rendered with ReportLab + Matplotlib `Agg` histograms, summary table, rule-based observations, source footer).
- **Session 2 — Phase 6 (`stats_service.py`)**: `GET /api/stats/overview` (auth creator dashboard) and `GET /api/stats/public` (real counts with `is_demo` separated).
- **Phase 0 (`test_phase0_additions.py`)**: Verified with `pytest`: **40/40 tests passing**.
- **Phase 1–3 (Frontend in `frontend/`)**:
  - Vite + React + Tailwind v4 (`src/index.css` midnight navy + electric violet theme tokens), `src/api/client.js` (Axios + JWT + 401 logout), `AuthContext`, `ToastContext`, `ProtectedRoute`, `AppShell` (sidebar + mobile drawer + user initials card), `src/assets/polaris-logo.svg`.
  - `BipolarSpectrum.jsx` (gradient track, midpoint tick, live value pill, keyboard arrows/Home/End, pointer/touch support, `vote`/`preview`/`readonly` modes, optional explanation).
  - French UI pages (with English tagline *Beyond Opinions. Discover Perspectives.*): `LandingPage`, `LoginPage`, `RegisterPage`, `DashboardPage`, `ExplorePage`, `CreateSurveyPage` (5-step wizard + white question editor card), `VotePage` (review + confirmation + `X-Participation-Token` in `localStorage`), `ResultsPage` (Aperçu, Statistiques, Consensus, Évolution + 403 blind handling + PDF download), `BattlePage`, `DecisionPassportPage`, `MySurveysPage`, `AnalyticsIndexPage`, `ProfilePage`.
- **Phase 4 (Frontend Tests)**: Added in-memory `localStorage` fallback in `frontend/src/test/setup.js` for Node 26/jsdom compatibility. Verified with Vitest + RTL: **5 test files, 11/11 tests passing**.
- **Phase 5 (Build & E2E Verification)**:
  - `npm run build` succeeded (`dist/index.html`, CSS 60.82 kB, JS 792.97 kB).
  - Live Flask + Vite preview proxy (`http://127.0.0.1:5173/api/...`) verified across all 5 journeys (register/login/dashboard, create/questions/publish, explore/participate/submit + duplicate token 409 guard, results/consensus/battle, decision passport JSON + 26,058-byte `%PDF-` download).
  - **Mockup note**: `POLARIS_MOCKUP` image was not attached to the prompt, so `docs/design/mockup.jpg` could not be saved or visually compared pixel-by-pixel.
- **QA, Demo Seed, Security Audit & Documentation**:
  - **Demo Seed (`backend/seed.py`)**: Idempotent script with `--reset` deleting ONLY `is_demo=True` records. Seeds 2 demo users (`claire.dubois@polaris.demo`, `thomas.bernard@polaris.demo`) and 13 demo surveys (high/moderate/polarized bimodal >=40 responses, few responses, multiple_choice, yes_no, ranking, open_ended, blind, anonymous, and 3 dated waves). Added visible `Démo` badge in `ExplorePage.jsx`, `MySurveysPage.jsx`, `VotePage.jsx`, and `ResultsPage.jsx`. Verified via `backend/tests/test_seed.py`.
  - **Security Audit**: Added `SlidingWindowRateLimiter` (`backend/app/utils/rate_limit.py`) on `POST /api/auth/login` (10 req / 60s, `429 RATE_LIMITED` + `Retry-After`) and tightened `ProductionConfig.CORS_ORIGINS` (no wildcard `*` default). Verified via `backend/tests/test_security_audit.py` (4 regression tests).
  - **Full Test Run**: `pytest` **45/45 passed**; `vitest` **11/11 passed**; `vite build` succeeded; E2E smoke check passed across all 5 journeys.
  - **French Documentation**: Created `README.md`, `docs/ARCHITECTURE.md`, `docs/DATABASE.md`, `docs/API.md`, `docs/BACKEND_EXPLANATION.md`, `docs/CONSENSUS_FORMULA.md`, `docs/USER_GUIDE.md`, and `docs/TESTING.md`.

## Remaining (Future Sessions)
- Attach/save `docs/design/mockup.jpg` if pixel-level visual diffing against the original mockup is still needed.
- Optional: code-split `recharts` / routes in Vite if you want to eliminate the >500 kB chunk size notice.
- Production PostgreSQL migrations (Flask-Migrate / Alembic) and deployment setup.

## How to Run
1. Install backend dependencies:
   ```powershell
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Run backend tests (40 tests, in-memory SQLite):
   ```powershell
   .venv\Scripts\python.exe -m pytest -q
   ```
3. Run frontend tests (11 tests) and production build:
   ```powershell
   cd frontend
   npm test -- --run
   npm run build
   ```
4. Start both servers in development:
   ```powershell
   # Terminal 1 (Backend on :5000)
   .venv\Scripts\python.exe run.py
   # Terminal 2 (Frontend on :5173 with /api proxy)
   cd frontend; npm run dev
   ```
