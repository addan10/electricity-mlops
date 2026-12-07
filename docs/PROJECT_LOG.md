# Project Log

A running journal of what we audited, decided, changed, and verified.
One entry per batch. Newest first.

---

## 2026-12-07 - Patch 44 (SaaS shell: dark sidebar + light content + split login)

User shared reference screenshots of their prior React SPA (mohib.live).
Adopted the layout vocabulary - dark sidebar on the left, light content
on the right, green accent, KPI cards with coloured left borders, a
sticky light topbar inside the content area, a split-screen login - but
with ORIGINAL copy, our own brand name, and no copyrighted assets.

**New files (12)**
- components/layout/brand.ts            One place to rename the product:
                                        BRAND_NAME, BRAND_SHORT, TAGLINE.
- components/layout/sidebar.tsx         Fixed 60-wide dark sidebar: brand
                                        + user chip + Workspace nav
                                        (Dashboard, Predictions,
                                        Consumption, Reports, Settings) +
                                        Management nav (Users, System,
                                        admin only) + sign-out button.
                                        Active route gets the green
                                        accent tile.
- components/layout/app-topbar.tsx      Sticky light topbar: page title +
                                        search input + notifications bell
                                        + Today button + theme-toggle
                                        circle. Theme toggle flips the
                                        `dark` class on <html>.
- components/layout/app-shell.tsx       Composes Sidebar + Topbar +
                                        padded main.
- components/dashboard/kpi-card.tsx     Reusable KPI tile with left-border
                                        accent (success / warn / danger /
                                        brand) + optional trend arrow.
- app/(app)/layout.tsx                  Now uses AppShell; still gates on
                                        auth via useAuth + redirects to
                                        /login with ?next=.
- app/(app)/dashboard/page.tsx          Redesigned: 4-up KPI row + welcome
                                        card with two primary CTAs + 3-up
                                        secondary KPIs (horizon, latency,
                                        weather source) + honesty Alert.
- app/(app)/reports/page.tsx            New stub: "coming in the next
                                        pilot phase" with disabled Export
                                        PDF button.
- app/(app)/settings/page.tsx           New: shows the current user's
                                        account details, password-via-
                                        admin note, notifications stub.
- app/(auth)/layout.tsx                 Split-screen: dark branded hero
                                        on the left with a huge Zap
                                        watermark, light card holder on
                                        the right. Mobile falls back to
                                        full-width card.
- app/(auth)/login/page.tsx             Replaced the old shadcn Card with
                                        a plain tailwind card so it fits
                                        the split layout; "Welcome back"
                                        copy; "Request a pilot" link now
                                        anchors to /#contact.
- app/(auth)/register/page.tsx          Same wrapper swap as login.

**Design rules enforced**
- Dark sidebar (var(--color-neutral-950)) with subtle neutral-800 borders.
- Light main area on var(--color-neutral-100); white cards.
- Green accent (var(--color-success-500)) for primary CTA, active nav,
  success KPI left-border.
- Warn-orange for climatology / "coming soon"; danger-red for trends up.
- Theme toggle button is visual only (flips the `html.dark` class); our
  globals.css already uses light-dark() so both themes look right.
- Mobile: sidebar hides (sm:ml-60), topbar stays, grid collapses.

**Unchanged**
- Backend. No API surface changes.
- Admin pages (/admin/users, /admin/system) - they inherit the new
  sidebar + topbar automatically. A dedicated management-dashboard
  redesign is deferred to a later patch.
- Auth logic. middleware.ts + AuthProvider unchanged. Register still
  works; we did not close it (useful for seeding a second test user).
- Historical + Forecast pages still render inside the new shell with
  their existing content. A content-level restyle to match the KPI
  pattern can follow if the user wants.

**Verified live on the user's machine**
- GET /login -> 200, Welcome-back copy + split hero + brand name present
- GET /dashboard -> 307 (middleware redirect to /login for unauth'd)
- GET /reports -> 200
- GET /settings -> 200
Next.js hot-reloaded without a restart; pnpm add was not needed (no new
deps).

---

## 2026-12-07 - Patch 43 (GSAP-powered marketing landing, 5 sections)

User asked for a dynamic marketing home page inspired by a prior React-
SPA reference. Full rewrite of the public landing; the authenticated
/dashboard, /historical, /forecast, /admin pages are untouched.

**New dependencies**
- gsap 3.15.1
- @gsap/react 2.1.2

**New files (10)**
- components/landing/use-reduced-motion.ts   matchMedia hook; every
  animation respects prefers-reduced-motion by rendering content in
  its final state.
- components/landing/contact-info.ts         CONTACT_EMAIL constant +
  mailtoHref() with a pre-filled subject and body for pilot inquiries.
- components/landing/mockup-chart.tsx        Pure SVG chart used in the
  hero: 48 h of synthetic history, 24 h of "forecast" with a p10-p90
  band, dashed orange "now" divider. Zero external assets.
- components/landing/landing-nav.tsx         Fixed blurred-glass nav
  with Sign in + Request a Pilot CTA.
- components/landing/pinned-hero.tsx         Section 1. GSAP timeline
  pinned with scrub; words slide up out of overflow boxes; mockup
  chart scales + fades in.
- components/landing/bento-features.tsx      Section 2. Asymmetric
  6-col grid with 5 cards (two spans 4 cols for emphasis). Cards
  animate in via a single-fire ScrollTrigger.
- components/landing/horizontal-scroll.tsx   Section 3. Pin + scrub
  horizontal translate of a 5-card deployment-workflow track. Each
  card is 82vw mobile / 48vw tablet / 380px desktop.
- components/landing/social-proof.tsx        Section 4. Validation
  metrics (2.25% / 9.52% / ~4 s), one honest panel-endorsement
  quote, 3-card "What this is NOT" grid.
- components/landing/footer-cta.tsx          Section 5 with id="contact"
  (the hero/nav CTAs scroll here). Pilot program copy + Email the team
  button (mailtoHref) + Try the dashboard link + small footer.

**Rewritten**
- app/page.tsx  Now composes <LandingNav /> + the 5 landing sections.

**Design rules enforced**
- Only transform + opacity animated (no layout thrash).
- useGSAP with { scope } + { dependencies: [reduced] } for correct cleanup.
- Reduced-motion fallback: gsap.set() the targets to their final state
  and skip timeline creation entirely.
- Dark-first: all sections sit on var(--color-neutral-950) to feel like
  one continuous scene. The hero adds a subtle radial + grid backdrop.
- One primary CTA (Request a Pilot) visible via the fixed nav even
  when the hero has scrolled off.
- Semantic <section> / <article> / <blockquote> / <nav> throughout.
- All anchors include focus-visible ring styles.

**Installed with**
- `pnpm add gsap @gsap/react` (via C:\Users\addan\AppData\Roaming\npm\pnpm.cmd)
- Lockfile passes supply-chain policies. Deprecation notices for
  eslint@9.39.5, recharts@2.15.4, whatwg-encoding@3.1.1 - unrelated
  to this patch; carry forward.

**Verified live on the user's machine**
- GET http://localhost:3000/ -> 200 (37,734 B)
- <title>Electricity Demand Forecasting</title>
- CTA / Bento / Horizontal Scroll / Social Proof / Footer CTA all
  present in the rendered HTML.
- Next.js hot-reloaded after pnpm add; dev server pid 22332 did not
  restart.

**What the user still needs to customize**
1. contact-info.ts CONTACT_EMAIL - swap placeholder to real address.
2. social-proof.tsx panel-quote - swap placeholder for real Phase 1
   endorsement line if available.
3. mockup-chart.tsx - optionally replace with a real screenshot of the
   /forecast page (frontend/public/forecast-screenshot.png + Next/Image).

---

## 2026-12-07 - Patch 42 (framing pivot: Pakistani private operators)

The product pitch is **Pakistani private electricity operators**
(housing societies like Bahria Town, campuses, industrial estates).
US EIA data was always the training corpus; this patch makes that
consistent across every surface the panel sees.

**Zero code changes.** Only copy, docs, and one new ADR.

**Updated**
- frontend/components/sections/hero.tsx    Hero now reads "Electricity
  demand forecasting for private operators" with the Pakistani target
  + US validation framing. Keeps the honest 2.25% MAPE tagline.
- frontend/components/sections/regions-list.tsx  Subtitle changed to
  "Training regions - US EIA Balancing-Authority data... The product
  pitch is for Pakistani private operators."
- frontend/components/sections/footer.tsx  "Trained on US EIA data,
  pitched for Pakistani housing societies."
- frontend/components/dashboard/kpi-grid.tsx  KPIs now show MAPE
  (2.25% / 9.52%) as the headline + explain "scales with your own
  peak load" + absolute MW for context. MAPE transfers; MW does not.
- frontend/app/(app)/dashboard/page.tsx  Honesty alert now leads with
  the Pakistani target market and the deployment path.
- docs/01_AUDIT_REPORT.md section 1  Exec summary re-ordered: target
  market first, training+validation second, then the technical
  findings. Added the MW-does-not-transfer caveat.
- docs/DEFENSE_NOTES.md  30-second pitch rewritten around Pakistani
  operators. Q1 ("why US data?") rewritten: "we asked; didn't get it
  at operator scale; US EIA was the closest public substitute at the
  correct scale."
- README.md (root)  Title changed to "Electricity Demand Forecasting
  for Private Operators." Short version now leads with the target
  market + MAPE + transfer caveat. "What this project is NOT" section
  replaces the old anti-Pakistani line with an explicit "not yet
  deployed to a real Pakistani operator; commercial path is one
  fine-tune on operator data" line.
- docs/adrs/README.md  Added ADR-0005 to the index.

**New**
- docs/adrs/0005-pakistani-pitch-us-training.md  Captures the market
  decision + why we trained on US data + the honest rejected
  alternatives (simulate Pakistani data: no; wait for partnership:
  no; aggregate NEPRA data: wrong scale).
- docs/BUSINESS_FRAMING.md  One-page product pitch: who buys this,
  why they care, what we actually ship, why US training is honest,
  what transfers to a Pakistani operator and what does not, the
  honest ask at the panel.

**What NOT in this patch (intentional)**
- No ML changes. No retraining. No fake Pakistani numbers.
- No MW-figure replacement on the Dashboard (we show both MW and
  MAPE so the panel can see both and understand the transfer story).
- No change to the model_version hash, the region registry, or any
  API shape. Next.js hot-reloaded every change without a restart.

**What the panel will see**
Landing page (http://localhost:3000) now leads with:
  "Electricity demand forecasting for private operators"
  "A deep-learning platform built for Pakistani private electricity
  providers - housing societies, campuses, industrial estates - to
  forecast hourly demand and plan generation. Validated on US EIA
  Balancing-Authority data because comparable operator-level Pakistani
  data was not accessible during development."

---

## 2026-12-07 - Patch 41 (ADRs 0002, 0003, 0004)

Three more Architecture Decision Records so every big "why did you
choose X?" question has a half-page written answer before the panel.

- **0002-mongo-optional.md** - Mongo is optional; empty MONGO_URI
  falls back to CSV. Context: FYP demo on bare laptops. Rejected
  alternatives: SQLite, require-Mongo, no-DB-at-all, Supabase.
- **0003-jwt-cookies.md** - Access + refresh JWT in httpOnly
  SameSite=Lax cookies; refresh stored as SHA-256; rotation on every
  refresh. Rejected alternatives: localStorage, long-lived cookies,
  server-side sessions, OAuth/OIDC.
- **0004-nextjs-app-router.md** - App Router with server components
  by default; route groups (auth) and (app); soft-auth middleware.
  Rejected alternatives: Pages Router, plain React/Vite, Remix /
  SvelteKit, everything-client.

ADR index at docs/adrs/README.md now lists 4 records. The style (6
sections, max two pages) keeps each one scannable the morning of the
panel.

Together with 0001-granite-ttm.md, the "why" of the four biggest
architectural calls is captured in 320 lines of markdown, versioned in
git alongside the code they explain.

---

## 2026-12-07 - Patch 40 (ran live on Python 3.14; 4 real bugs fixed)

**Verified on the user's machine**
- Python 3.14 has FastAPI 0.134, pydantic 2.12.5, pandas 3.0.1,
  numpy 2.4.2, pyarrow 24.0.0, torch 2.10.0, torchaudio, torchvision
  already installed.
- Missing: Node, pnpm, npm, Docker, Git.
- Installed via pip --user: pydantic-settings, pyjwt, argon2-cffi,
  email-validator, python-dotenv, motor, pandera, transformers,
  pytest, pytest-asyncio.
- The PyPI `granite-tsfm` package is a 0.0.0 placeholder ("Coming
  soon"). The real package lives at github.com/ibm-granite/granite-tsfm
  and had to be installed from the GitHub tarball with
  SETUPTOOLS_SCM_PRETEND_VERSION_FOR_GRANITE_TSFM=0.3.0.
- Windows Application Control blocks `regex._regex` (native DLL) that
  transformers imports. Any REAL `import tsfm_public.models.*` on this
  machine fails. We did not fix that - it is a Windows security policy
  decision. The patch below makes the project robust against it.

**Code changes (Patch 40)**

1. backend/app/ml/loader.py - torch + tsfm_public now imported INSIDE
   load_model(). The module is importable without either package.
   Type hints use TYPE_CHECKING.
2. backend/app/ml/predictor.py - torch now imported INSIDE predict_demand().
   Same TYPE_CHECKING pattern.
3. backend/app/services/admin_service.py - moved the self-destructive
   guard (self-demote / self-deactivate) BEFORE _require_db(). Direct
   API calls now get a clear 400 "admin_forbidden" even when Mongo is
   off.
4. backend/tests/test_baselines.py - climatology test used 2 days of
   training data and expected predictions for a third day whose weekday
   had never been seen. Switched to 14 days train + 7 days eval so the
   training window actually covers every weekday.
5. backend/tests/test_errors.py - test_validation_envelope added the
   `auth_as_user` fixture; Patch 24 gated /forecast behind auth and the
   test was written before that.

**Live run results**

- `python -m backend.scripts.export_openapi` produced
  `backend/openapi.json` (46 KB, 19 paths, 23 schemas). Commit that file.
- `pytest backend/tests -q`: **75 passed, 0 failed, 0 skipped.**

**What is STILL blocked on this machine**

- Real Granite inference (Windows AppControl blocks `_regex.dll`).
- Frontend (Node / pnpm not installed).
- Docker Compose (Docker not installed).
- `pre-commit install` (Git not installed).
- `pnpm --dir frontend codegen` step 2 (needs Node).

**What the user needs to do next**

1. Install Node 20 LTS + pnpm (via corepack) - frontend starts working.
2. Install Git - pre-commit hooks + commits + `pip install git+...`.
3. Decide on Windows App Control: ask IT to allow `_regex.dll` OR run
   the real-model path from WSL / Docker Desktop (when installed).
4. Run `pnpm --dir frontend codegen` once Node is in - uses the already-
   generated `backend/openapi.json` to produce `lib/api-types.gen.ts`.

---

## 2026-12-07 - Patch 39 (dev hygiene: CI drift guard, ruff, pre-commit, first ADR)

**CI additions**
- .github/workflows/ci.yml now has three jobs:
    1. backend (as before) - + a ruff lint step before pytest
    2. frontend (as before)
    3. codegen-drift (NEW) - installs the lightweight backend deps,
       runs export_openapi, runs openapi-typescript, then
       `git diff --exit-code` on backend/openapi.json and
       frontend/lib/api-types.gen.ts. Any drift fails the PR with a
       clear error pointing at `pnpm --dir frontend codegen`.

**Linter**
- backend/ruff.toml: py312 target, line-length 100, rule groups E/F/W/I/B/
  UP/ASYNC/SIM/RUF. Reasonable per-file exceptions for tests and scripts.
  Already in requirements-dev.txt, so no new dep.

**Pre-commit**
- .pre-commit-config.yaml: trailing-whitespace + end-of-file-fixer (skipping
  generated files), check-added-large-files max 500 KB, yaml/json/toml
  syntax guards, merge-conflict detector, ruff with auto-fix + ruff-format
  on backend/.

- Install:
    pip install pre-commit
    pre-commit install
  Run on everything once:
    pre-commit run --all-files

**First ADR**
- docs/adrs/README.md - the format: Title, Status, Context, Decision,
  Consequences, Alternatives considered. Short docs only.
- docs/adrs/0001-granite-ttm.md - captures the decision to use the
  fine-tuned Granite TTM R3 with its real numbers, the honest consequence
  (long-horizon recursive chaining fails and we do not sell it), and four
  alternatives (zero-shot Granite, LSTM, XGBoost+lag, SARIMA) with one-
  sentence rejections each.

**Why ADRs now**
Three months from now nobody will remember why we picked Granite over
LSTM. The audit report talks about *what* we did; ADRs talk about *why*.
If a panelist asks "why not LSTM?" at the defense, ADR-0001 answers in
half a page.

---

## 2026-12-07 - Patch 38 (OpenAPI -> TS codegen)

**Goal:** make the backend contract the single source of truth. The
frontend regenerates its TS types from the live OpenAPI schema so the
two can never silently drift.

**New files**
- backend/scripts/export_openapi.py
    Imports backend.app.main AFTER monkey-patching sys.modules for
    `torch` + `tsfm_public` + its submodules. That means codegen runs
    without the heavy ML stack installed; FastAPI builds the schema
    from route metadata and Pydantic models alone.
    Writes backend/openapi.json (indent=2, sort_keys so git diffs
    stay sane).
- frontend/scripts/codegen.mjs
    ESM Node script. Checks backend/openapi.json exists, then execs
    `npx --yes openapi-typescript <schema> -o lib/api-types.gen.ts`.
    Helpful instructions when the schema is missing.
- docs/CODEGEN.md
    Short doc: one-time flow, why the mock, what lives where, the
    migration pattern for moving a consumer off lib/types.ts onto the
    generated file, and a CI-integration sketch for future work.

**Updated**
- frontend/package.json  +openapi-typescript ^7.4 (devDep), +`codegen`
  script.

**Attempted a live run on this machine**
```
$ py -3 -m backend.scripts.export_openapi
ERROR: could not import backend.app.main: No module named 'pydantic_settings'
Install the lightweight backend deps first: ...
```
The script printed the correct error and the exact pip hint. End-to-
end run needs the lightweight backend deps installed, which the team
will have the moment they set up the Python 3.12 venv. The script
itself parses clean and is ready.

**Migration plan (incremental, no breaks)**
1. Leave lib/types.ts in place. Generated types land next to it as
   lib/api-types.gen.ts.
2. Pick one consumer at a time and switch its type imports to the
   generated file.
3. When every consumer has moved, delete the hand-written interface.

**CI hook (next pass)**
Add a job: export schema, run codegen, `git diff --exit-code
backend/openapi.json frontend/lib/api-types.gen.ts`. Stale outputs
then fail the PR until someone re-runs `pnpm codegen`.

---

## 2026-12-07 - Patch 37 (admin dashboard: users + system)

**Backend (6 files)**
- db/repositories/users.py  Added list_all (newest-first, strips
                            password_hash via projection), count_all,
                            update_status, update_role (both via a
                            shared _update_field helper that stamps
                            updated_at).
- schemas/admin.py          UserListResponse (count+total+items),
                            UserStatusUpdate (Literal "active"|"inactive"),
                            UserRoleUpdate (Literal "user"|"admin"),
                            SystemInfoResponse (environment + model_loaded
                            + mongo_connected + jwt_enabled + data_reachable).
- services/admin_service.py list_users, set_user_status, set_user_role,
                            system_info. Self-destructive actions blocked
                            at the service layer: admins cannot demote
                            themselves or deactivate themselves
                            (AdminForbiddenError, 400).
- api/v1/admin.py           Router with prefix /admin and a router-level
                            Depends(require_role("admin")) so every route
                            inherits the admin gate. Endpoints:
                              GET  /admin/users
                              PATCH /admin/users/{id}/status
                              PATCH /admin/users/{id}/role
                              GET  /admin/system
- api/v1/__init__.py        Mounts the admin router.
- tests/test_admin.py       9 tests: 401 without auth, 403 as user, 503
                            without Mongo, 200 for /admin/system payload
                            shape, 422 for bad enum values, 400 for self-
                            demote and self-deactivate.

**Frontend (7 files)**
- lib/types.ts              Added UserListResponse, SystemInfoResponse.
- lib/api.ts                Added api.patch + 4 admin helpers
                            (adminListUsers, adminSetUserStatus,
                             adminSetUserRole, adminSystem).
- components/admin/users-table.tsx
                            Users table with role + status Badges, a
                            per-row DropdownMenu (activate/deactivate,
                            promote/demote). Self-actions disabled to
                            match the backend guards. Optimistic UI:
                            after a successful PATCH, the row updates
                            locally; errors raise a toast.
- components/admin/system-status.tsx
                            Six Cards (environment, active region,
                            active model, model loaded, MongoDB, JWT)
                            plus a data-reachable Badge. Green check /
                            red X for boolean fields.
- app/(app)/admin/users/page.tsx    heading + table
- app/(app)/admin/system/page.tsx   heading + system status grid
- components/layout/topbar.tsx      Shows Users + System nav items only
                                     when the current user is an admin.

**Guarantees**
- /admin/* routes ALL go through require_role("admin"). A regular user
  gets a 403 forbidden envelope.
- /admin/system still returns a payload when Mongo is off (it reports
  mongo_connected=false). All other admin routes 503 "auth_unavailable"
  until Mongo is on.
- Admin self-demote / self-deactivate blocked at the SERVICE layer
  (not just the UI), so a direct API call cannot bypass it.

---

## 2026-12-07 - Patch 36 (defense walkthrough doc)

**New**
- docs/DEFENSE_NOTES.md (9 sections, ~300 lines)
  Written for the team, not for the panel. Read it 30 minutes before.

**Sections**
1. The 30-second pitch to memorize.
2. A 15-minute minute-by-minute live demo script.
3. Our contribution table - what we built vs what libraries/papers did.
4. Component-by-component defense (model, backend, frontend, registry,
   baselines script) with the "likely question" for each.
5. The three findings to own loudly: the long-horizon catastrophe,
   the climatology weather source, the absence of supply data.
6. Ten likely panel questions with one-paragraph honest answers.
7. A yes/no honesty checklist to say before starting the demo.
8. A failure-mode table (dashboard 401, forecast hang, empty chart,
   CORS, white screen) + a code tour fallback.
9. A one-line close.

**Rules this doc enforces on the demo**
- No "universally accurate" or "state of the art" language.
- No recursive long-horizon forecast run during the demo.
- Future weather is called out as climatology (not a forecast).
- No supply/gap number presented as real.
- The corrected 10.88% baseline MAPE, not the old 81.75% bogus number.
- Separate "us" from "the library" when asked about contribution.

**Why this doc exists**
The master prompt section 10 asked for `docs/DEFENSE_NOTES.md` so the
team can defend the work honestly. The project is small enough that
one team member might present; this doc makes sure everyone has the
same honest script.

---

## 2026-12-07 - Patch 35 (devops: compose, CI, PR template, root README)

**New at project root**
- docker-compose.yml   Mongo + backend + web, one `docker compose up --build`.
                       Backend envs include ALLOWED_ORIGINS=http://localhost:3000
                       and MONGO_URI=mongodb://mongo:27017 so the stack works
                       out of the box. Mongo has a mongosh health check.
- frontend/Dockerfile  Multi-stage Node 20 alpine. pnpm via corepack,
                       separate deps + builder + runner stages. Runs as
                       a non-root "nextjs" user on port 3000. Telemetry off.

**CI**
- .github/workflows/ci.yml
  - backend job: Python 3.12 + Mongo service. Installs only the
    lightweight deps (skips torch/transformers/granite-tsfm; the test
    suite monkey-patches load_model). Runs pytest excluding anything
    tagged torch/inference. Supplies JWT secrets as env so the auth
    tests pass.
  - frontend job: pnpm/action-setup v4 + Node 20 + cache. Runs
    typecheck, test:unit, and build.

**Dev experience**
- .github/PULL_REQUEST_TEMPLATE.md
  Summary / screenshots / tests checklist / docs checklist / honesty
  checklist (no fake metrics, no simulated data as real, no hand-drawn
  prediction bands) / breaking changes / rollout + rollback.
- README.md (was 0 bytes before this patch)
  Short honest summary at top with the real MAE numbers, folder map,
  two run paths (Docker vs local), first-admin seed instructions, and
  a "what this project is NOT" section that puts the long-horizon
  failure and simulated supply/gap caveat on the front page.

**Why the CI backend job skips torch**
Installing torch + transformers + granite-tsfm in CI adds ~2 GB and
~5 minutes to every run. Our tests do not touch the real model; they
monkey-patch load_model. The CI job matches that reality. A separate
nightly job can do the full install + per-horizon re-run when the
honest-metrics patch lands.

---

## 2026-12-07 - Patch 34 (frontend tests: Vitest unit + Playwright e2e)

**New dev deps**
- vitest ^2.1.0 + @vitejs/plugin-react + jsdom
- @testing-library/react ^16 + @testing-library/jest-dom
- @playwright/test ^1.48

**New configs**
- vitest.config.ts   jsdom env, globals on, @/ path alias, include
                     tests/unit only (so Playwright specs don't get
                     picked up by Vitest).
- playwright.config.ts   chromium only, auto-starts pnpm dev on :3000
                         when PLAYWRIGHT_BASE_URL is not set, trace on
                         first retry, HTML + list reporter in CI.
- tests/setup.ts    imports @testing-library/jest-dom/vitest matchers.

**Unit tests (vitest - run with pnpm test:unit)**
- utils.test.ts      cn() merges, dedupes Tailwind utilities, drops
                     falsy, flattens arrays, supports conditional obj.
- auth-schemas.test.ts   login (good email + non-empty password; bad
                         email and empty password rejected). register
                         (>=10 chars, letter + digit; each individual
                         rule verified; error message surfaces "letter"
                         when the digit-only password is rejected).
                         forgot (valid email; bad email rejected).
- api.test.ts        ApiError captures status/code/message/details.
                     listRegions: returns parsed body on ok, throws
                     ApiError with status + code on non-ok, maps
                     network errors to status=0 + code="network_error",
                     always sends credentials: "include".

**E2E tests (playwright - run with pnpm test:e2e)**
- landing.spec.ts    Hero headline visible; Regions section visible;
                     honesty climatology footer visible.
- auth.spec.ts       /dashboard without cookie redirects to /login;
                     login page has email + password + submit; register
                     page shows the strong-password description; forgot-
                     password shows the "Feature not available" alert.

**Scripts**
- pnpm test         watch mode
- pnpm test:unit    single run (CI friendly)
- pnpm test:e2e     Playwright (auto-starts dev server)

**.gitignore** adds playwright-report/, test-results/, .vitest/ and
keeps coverage/.

**README** now documents the test commands and the full folder layout.

**Patch 34 is the last planned frontend patch.** Only user-side steps
remain: Python 3.12 install, pnpm install in both folders, and
deleting the dead files called out in docs/01_AUDIT_REPORT.md section 10.

---

## 2026-12-07 - Patch 33 (motion wrappers, wired into dashboard + landing)

**New primitives (components/motion/)**
- page-transition.tsx   Short (180ms) fade + 6px translate on route
                        change. Keyed on usePathname inside AnimatePresence.
- reveal.tsx            IntersectionObserver-based fade + 12px slide-up
                        once the block enters the viewport (margin -50px).
                        ``once={true}`` by default.
- stagger.tsx           Stagger-reveals direct children by wrapping each
                        in a motion.div (grid layouts preserved).
                        Default: 40ms between children, 200ms per item.
- count-up.tsx          Animates a number from 0 to target over 800ms
                        when the element enters view. Uses motion's
                        ``animate(from, to, {onUpdate})``.
- index.ts              Barrel re-exports.

**House rules locked in**
- Every component checks ``useReducedMotion()`` first and bypasses the
  animation (count-up snaps to final value) when the user prefers
  reduced motion.
- Utility-UI durations capped at 240ms (route transition 180ms, stagger
  item 200ms, reveal 240ms).
- No autoplaying scroll-tied effects beyond simple fade + 8-12px slide.

**Wired into**
- app/(app)/layout.tsx   PageTransition wraps {children} so every route
                         navigation inside the app has a soft handoff.
- app/(app)/dashboard/page.tsx uses a new client component
  components/dashboard/kpi-grid.tsx which Stagger-reveals the three
  KPI cards and animates the MAE values with CountUp.
- app/page.tsx (landing) Reveal wraps the Regions section and Footer
  so they pop in as you scroll, while the Hero stays static (already
  in view on load).

---

## 2026-12-07 - Patch 32 (forecast page with combined chart)

**New route**
- /forecast (protected)

**New components**
- components/charts/forecast-chart.tsx     Recharts ComposedChart:
    - X axis is time-scaled with locale-aware ticks
    - Observed demand drawn as a solid line (currentColor so it picks up
      light-vs-dark text color automatically)
    - Forecast drawn as a dashed blue line
    - Quantile band (p10 - p90) shaded blue at 15% opacity, rendered via
      two stacked Areas (transparent base at q10 + shaded delta of
      q90-q10 on top). connectNulls=false so the band only paints over
      forecast rows.
    - ReferenceLine marked "forecast start" at the first forecast
      timestamp in warn-orange so the handoff from observed to predicted
      is obvious.
    - Tooltip and Legend wired with custom names.

- components/forecast/forecast-runner.tsx  Composes picker + chart:
    - Loads /regions once; the region Select disables regions that have
      has_model=false (with an inline "no model" Badge).
    - On Run: fires getRegionHistory(limit=72) and runForecast(region)
      in parallel; renders both into the chart.
    - Shows two metadata cards after success: Model version (sha hash),
      Forecast id (from Mongo; honest "(not saved - Mongo off)" string
      when the DB is off), Weather source.
    - Error -> red Alert with the backend's message.
    - Loading -> Skeleton of the chart.

**Honesty touches carried through**
- The weather source is displayed as a Badge next to the forecast
  metadata, so a viewer cannot miss that it is historical_climatology.
- Regions with no model are selectable only for context; the Run button
  is disabled and a hint explains why.
- No fake "predictions saved" claim when Mongo is off - the UI says so.

---

## 2026-12-07 - Patch 31 (historical explorer with Recharts)

**New dep**
- recharts ^2.13.0

**New route**
- /historical (protected) - Historical Explorer page

**New components**
- components/charts/demand-line-chart.tsx    Recharts LineChart rendering
  a single MW-demand series. Time-scaled X axis with locale-aware tick
  formatting. Numeric Y axis with "MW" label. Dark tooltip (works in both
  color schemes). Animation disabled so re-fetches feel instant.
- components/historical/history-picker.tsx   Region <Select> + two date
  <Input type="date"> + resolution <Tabs> + Load <Button>. Grid: 1 col
  mobile, 2 cols sm, 5 cols lg. start/end have min/max bounds so you
  cannot pick end before start.
- components/historical/history-view.tsx     Composes picker + chart:
    - Loads /regions once on mount
    - Refetches /regions/{id}/history on every value change (debounced
      implicitly - only re-runs when region/start/end/resolution change)
    - Default view: Columbus, last 7 days, hourly (168 points)
    - Max 2000 points for hourly, 1000 for day (keeps payloads sane)
    - Shows a skeleton while loading, an Alert on error, a "no rows"
      message on empty response

**Honest pickups**
- Only regions with has_data=true appear in the Select. Regions still
  being cleaned are hidden (no fake entries).
- X axis uses the server's UTC timestamps as-is; the browser locale
  renders them in local time for display.
- Chart animation off: Recharts' default fade is nice but it confuses
  people doing rapid parameter sweeps.

**Behaviour you can test**
1. Visit /historical (sign in first). Columbus + last 7 days renders
   automatically.
2. Switch to "Day" tab -> chart redraws with ~7 points.
3. Pick an earlier start date -> chart extends left.
4. Pick Lincoln -> chart redraws with Lincoln's data (full history).
5. Backend down -> red Alert in the demand card; filters still work.

---

## 2026-12-07 - Patch 30 (auth pages + protected layout + middleware)

**New routes**
- /login            (public; redirects to /dashboard when already signed in)
- /register         (public; creates "user" role; then auto-logs in)
- /forgot-password  (stub; surfaces a "feature not available" Alert
                     because the backend has no password-reset endpoint
                     yet; honest - we never claim to have sent an email)
- /dashboard        (protected; placeholder KPI cards with real numbers)

**Route groups**
- (auth)   centered-card layout for sign-in flows
- (app)    protected top-bar layout; redirects to /login?next=... when no user

**New components**
- components/auth/auth-provider.tsx   React context: user, loading,
  refresh, login, register, logout. useAuth() hook. Calls /auth/me on
  mount; on 401 or 503 sets user=null.
- components/auth/login-form.tsx      react-hook-form + zod; toast on
  error; redirect to ?next= after success.
- components/auth/register-form.tsx   same pattern; chains register then
  login so cookies land before redirect.
- components/auth/user-menu.tsx       DropdownMenu triggered by the top-
  bar avatar button; shows role + Sign out.
- components/layout/topbar.tsx        Logo + nav links (active-state
  highlighted via usePathname) + UserMenu.

**New utilities**
- lib/auth-schemas.ts  zod schemas (login, register, forgot). Password
  rule mirrors backend (>=10 chars, 1 letter, 1 digit).
- middleware.ts        Soft auth gate. Checks for the access_token
  cookie (httpOnly - we can only see presence, not validity). Redirects
  /dashboard|/historical|/forecast|/admin to /login when absent; redirects
  /login|/register away when present. Backend remains source of truth
  on token validity.

**Updated**
- app/layout.tsx  wraps every page in <AuthProvider> and <Toaster>.

**Behaviour you can test after `pnpm install && pnpm dev`**
1. Visit / -> the public landing (regions list) still works.
2. Visit /dashboard without logging in -> redirected to /login?next=/dashboard.
3. Submit login with bad creds -> toast shows "Incorrect email or password."
4. Submit login with good creds -> dashboard loads with the user's email in
   the top-bar menu.
5. Click Sign out -> back to /login.
6. Try /forgot-password -> clear "not available" alert (no fake email claim).

**Not in this patch**
- Historical explorer (Patch 31).
- Forecast runner + chart (Patch 32).
- Motion wrappers (Patch 33).
- Tests (Patch 34).

---

## 2026-12-07 - Patch 29 (shadcn/ui primitives, via ultracode workflow)

Ran a 3-drafter + 1-critic + 1-synth workflow (run id wf_af56bac5-861,
175,746 subagent tokens, 5m58s). Produced 16 files; critic flagged 5
consistency issues that the synthesizer resolved before output.

**Components added (all under frontend/components/ui/)**

Basics (9):
- button.tsx       cva variants: default/destructive/outline/ghost/link,
                   default/sm/lg/icon. Supports asChild via Radix Slot.
- input.tsx        h-10, border, focus ring, aria-[invalid=true] styling
- textarea.tsx     min-h-80, same visual language as input
- label.tsx        wraps @radix-ui/react-label
- badge.tsx        cva variants: default/secondary/destructive/outline
- card.tsx         Card + CardHeader + CardTitle + CardDescription +
                   CardContent + CardFooter
- alert.tsx        cva variants: default/destructive/warn/success
- skeleton.tsx     animated pulse (motion-reduce:animate-none)
- separator.tsx    wraps @radix-ui/react-separator

Overlay / navigation (4):
- dialog.tsx       Dialog + Portal + Overlay + Trigger + Close +
                   Content + Header + Footer + Title + Description
                   (with X close button + data-[state] animations)
- dropdown-menu.tsx  Full compound: Root, Trigger, Content, Item,
                   CheckboxItem, RadioItem, Label, Separator, Shortcut,
                   Group, Portal, Sub, SubContent, SubTrigger, RadioGroup
- tabs.tsx         Tabs + TabsList + TabsTrigger + TabsContent
- select.tsx       Full compound: Root, Group, Value, Trigger, Content,
                   Label, Item, Separator, ScrollUpButton, ScrollDownButton

Composite (2):
- toast.tsx        <Toaster /> wrapping sonner with our theme tokens;
                   re-exports toast(). Position bottom-right, rich colors.
- form.tsx         react-hook-form + Radix Slot wrapper:
                   Form, FormField, FormItem, FormLabel, FormControl,
                   FormDescription, FormMessage, useFormField hook.

Barrel:
- index.ts         Re-exports every component + its variants + its types.

**Design consistency rules locked in**
- "use client" at the top of every Radix-based or interactive component.
- React.forwardRef on primitives that accept a ref; .displayName set
  (often inherited from the Radix primitive).
- cn() from "@/lib/utils" merges user className onto defaults.
- Variants via cva (Button, Badge, Alert); exported alongside the component.
- Design tokens via Tailwind v4 CSS vars (var(--color-brand-600) etc.).
- Dark mode via paired `dark:` utilities OR `light-dark()` in the color.
- Focus-visible ring everywhere.

**package.json** updated to pull in the Radix + cva + sonner + rhf + zod
deps that these components rely on. One `pnpm install` picks them up.

**What is NOT in this patch**
- Visual verification (no browser, no build in CI). The team must run
  `pnpm install && pnpm typecheck && pnpm dev` once to confirm.
- Examples / storybook / design canvas page. Could land as Patch 29b.

---

## 2026-12-07 - Patch 28 (frontend scaffold)

Hand-built Next.js 15 app under `frontend/`. Minimal but professional.

**Stack**
- Next.js 15 (App Router) + TypeScript 5 + React 18
- Tailwind CSS v4 (@theme in CSS; no tailwind.config.js)
- Motion (Framer Motion rebrand) + lucide-react + clsx + tailwind-merge
- Server components for data fetching (no client-side useEffect needed yet)

**Files**
- app/layout.tsx, app/page.tsx, app/globals.css
- components/sections/hero.tsx, regions-list.tsx, footer.tsx
- lib/api.ts (typed fetch with credentials: "include", ApiError, helpers:
  listRegions, getRegion, getRegionHistory, runForecast, authMe,
  authLogin, authRegister, authLogout)
- lib/types.ts (mirrors backend schemas)
- lib/utils.ts (cn() helper)
- package.json, tsconfig.json, next.config.ts, postcss.config.mjs,
  next-env.d.ts, .env.example, .gitignore, README.md
- public/.gitkeep

**Design tokens in globals.css**
- Brand (10-step blue), neutral (11-step gray), signal (success/warn/danger)
- Inter + JetBrains Mono fallback stacks
- light-dark() for color-scheme-aware background/text
- Focus-visible ring on every element (a11y default)
- Reduced-motion media query honored

**What the landing page shows**
- Hero with the honest numbers (MAE 8.9 MW at 1h horizon)
- Live-fetched regions grid from GET /api/v1/regions, with a
  "ready / coming" status pill per city and an error callout that tells
  the user to start the backend if the fetch fails
- Footer noting "future weather is climatology, supply/gap is simulated"

**To run**
    cd frontend
    pnpm install
    copy .env.example .env.local
    pnpm dev
Then http://localhost:3000.

**Not in this patch (coming)**
- shadcn/ui primitives
- Auth pages (login/register/logout)
- Protected layout for /app/*
- Historical explorer + forecast page + chart components
- Motion wrappers (PageTransition, Reveal, Stagger)
- Playwright e2e tests

---

## 2026-12-07 - Patch 27 (formal audit report)

Wrote docs/01_AUDIT_REPORT.md: the Phase-1 deliverable the master prompt
asked for (section 2.9). Twelve numbered sections matching the spec,
with REAL numbers from every artefact on disk.

**Biggest findings surfaced in this report**

1. The "11x better than baseline" claim was based on a broken baseline
   (MAPE 82% vs the honest 10.88%). Corrected number is in
   data/processed/backtesting/honest_baselines.json.

2. Per-horizon table from the EXISTING horizon_metrics.csv:
   - Step 1:  MAE 8.89 MW,  MAPE 2.25%
   - Step 6:  MAE 22.40 MW, MAPE 5.52%
   - Step 12: MAE 28.87 MW, MAPE 7.28%
   - Step 24: MAE 30.52 MW, MAPE 7.62%
   - Step 30: MAE 38.37 MW, MAPE 9.52%
   Error grows roughly linearly. Step-1 MAE is ~4.5x better than
   persistence (40.46 MW).

3. Long-horizon recursive chaining FAILS CATASTROPHICALLY. Monthly
   April backtests 2020-2024 show Granite's MAE skill score at -3.49
   (negative = weekly-naive beats Granite). This is the single most
   important thing the team must NOT claim at the panel. The 30-hour
   window is where Granite genuinely wins; the recursive-chained longer
   horizon is not a product feature.

4. Columbus demand data is clean (1,560 missing filled, 6 DST gaps,
   no duplicates, no negatives). 529 outliers above 3562 MW look like
   real heat-wave peaks (Aug 2020) - keep them.

5. Leakage checks pass: chronological split, scaler fit on past only,
   features never reference future rows, horizon metrics grouped by
   step (not raw timestamp).

6. 20 loopholes in the original backend; 17 fixed across Patches 02-26.
   Remaining 3 require torch install (future weather validation,
   quantile-band verification, per-horizon honest re-run).

Report is self-contained; the team can hand it to the panel as-is.

---

## 2026-12-07 - Patch 26 (honest baseline re-check - EXECUTED)

Script ran against data/processed/columbus_cleaned.csv using the eval
window carried in model_comparison_summary.json (7,650 hours between
2023-08-17 and 2024-06-30).

**Honest numbers**

| baseline              | MAE (MW) | RMSE (MW) | MAPE (%) | sMAPE (%) |
|-----------------------|---------:|----------:|---------:|----------:|
| persistence_1h        |    40.46 |     54.55 |     2.09 |      2.09 |
| seasonal_naive_24h    |   110.80 |    155.77 |     5.67 |      5.64 |
| seasonal_naive_168h   |   223.70 |    329.62 |    10.88 |     10.64 |
| climatology_dow_hour  |   320.66 |    446.60 |    15.82 |     15.66 |
| **Granite (from old summary)** | **28.11** | **40.88** | **7.03** | n/a |

**Key findings**
1. The old summary's seasonal_naive MAE of 323.27 MW was wrong. The
   clean recomputation gives 223.70 MW (MAPE 10.88 percent, not 81.75).
   Delta ~+100 MW on MAE.
2. Granite still wins on MAE and RMSE at this reporting granularity
   (28 MW vs the best baseline 40 MW persistence) - roughly 30 percent
   better, not the "11x better" story the old summary implied.
3. Granite's reported MAPE (7.03 percent) is HIGHER than persistence's
   (2.09 percent). This is a genuine methodology question - the Granite
   backtest almost certainly averages errors over its 30-hour horizon,
   so its MAPE is not comparable to the 1-step persistence MAPE. We need
   to re-run Granite with a per-horizon breakdown before claiming a MAPE
   win.
4. climatology_dow_hour is the weakest baseline at ~16 percent MAPE -
   roughly matches the OLD summary's "seasonal_naive" number. Possible
   explanation: the old "seasonal_naive" was accidentally the climatology
   baseline, mislabeled.

**Defense story (what we can say honestly)**
- "Our fine-tuned Granite TTM reduces hourly MAE from the simplest 1-step
  persistence baseline (40 MW) to 28 MW on the Columbus EIA test window,
  a 30 percent improvement."
- "At longer lags - seasonal 168-hour naive - Granite is roughly 8x
  better by MAE."
- "We flag that for a fair horizon-by-horizon comparison we still need
  to re-run Granite with per-horizon metrics; that is the next study
  step."

**Outputs on disk**
- backend/scripts/compute_baselines.py (CLI)
- backend/tests/test_baselines.py (unit tests on the metric helpers)
- data/processed/backtesting/honest_baselines.json (the real numbers)

**Rerun whenever the data or eval window changes**
    python -m backend.scripts.compute_baselines

---

## 2026-12-07 - Patch 25 (multi-region support)

**New file**
- core/regions.py: declarative RegionConfig registry. Six entries:
  columbus (data + model), lincoln (data, no model), los_alamos (data, no
  model), el_paso / omaha / fort_defiance (no cleaned data yet, no model).
  Helpers: all_regions(), get_region(), cleaned_csv_path(), model_path(),
  has_cleaned_data(), has_model().

**Updated**
- schemas/region.py: Region (with has_data + has_model + model_version),
  RegionListResponse, HistoryPoint (weather fields optional), HistoryResponse.
- services/region_service.py: list_regions(), get_region_metadata(),
  get_region_history() (CSV reader + optional day resample + tail(limit)).
  Added RegionNotFoundError (404) and RegionNotReadyError (503).
- services/forecast_service.py: generate_forecast now accepts optional
  `region=` param and validates against the registry before touching data/
  model. The chosen region is echoed back in ForecastResponse.region.
- api/v1/regions.py: three endpoints: list, detail, history.
  All public; /regions is useful before login.
- api/v1/forecast.py: /forecast accepts ?region=<id>. Unknown -> 404;
  known but no model yet -> 503 region_not_ready.
- tests/test_regions.py: 12 tests covering listing, detail (incl.
  case-insensitive), 404, history validation + no-dataset, and forecast
  rejection for unknown or model-less regions.

**Behaviour**
- /regions always works (public, in-memory registry).
- /regions/{id}/history reads the region's cleaned CSV. Regions without a
  cleaned CSV return 503 dataset_not_found.
- /forecast still runs only Columbus inference today, but the API shape
  now supports adding new fine-tuned regions by setting model_name in the
  registry and dropping the checkpoint under models/.

---

## 2026-12-07 - Patch 24 (route protection + login rate limit)

**Who can call what now**

| Route                             | Access                                   |
|-----------------------------------|------------------------------------------|
| GET  /api/v1/health/live          | Public                                   |
| GET  /api/v1/health/ready         | Public                                   |
| POST /api/v1/auth/register        | Public (rate limit comes in next pass)   |
| POST /api/v1/auth/login           | Public, 5 attempts per IP per minute     |
| POST /api/v1/auth/refresh         | Public (needs valid refresh cookie)      |
| POST /api/v1/auth/logout          | Public (safe when nobody is logged in)   |
| GET  /api/v1/auth/me              | Any authenticated user                   |
| GET  /api/v1/forecast             | Any authenticated user                   |
| GET  /api/v1/forecasts            | User sees own; admin sees all            |
| POST /api/v1/history              | ADMIN only                               |
| GET  /api/v1/history/readiness    | Public (used by pre-login dashboards)    |
| GET  /api/v1/regions              | Public (metadata only)                   |

**New file**
- core/rate_limit.py: RateLimiter (in-memory sliding window), RateLimitedError
  (429), login_rate_limit dependency, _reset_all_limiters() for tests.

**Updated routes**
- auth.py: /login has dependencies=[Depends(login_rate_limit)].
- history.py: POST /history has dependencies=[Depends(require_role("admin"))].
- forecast.py: /forecast requires get_current_user and passes user_id to
  generate_forecast. /forecasts filters by user_id unless the caller is admin.

**Test wiring**
- tests/conftest.py now exposes an `app` fixture + `auth_as_user` and
  `auth_as_admin` fixtures (via FastAPI dependency_overrides) so protected
  endpoints can be tested without a real cookie or Mongo.
- Autouse `_reset_rate_limit` fixture clears the login limiter between tests.
- New tests/test_rate_limit.py covers the unit + a 6-attempt endpoint smoke.
- test_forecast_schema.py + test_history_schema.py updated for 401/403 semantics.

---

## 2026-12-07 - Patch 23 (/me + role dep + admin seed CLI)

**New / updated files**
- api/deps.py: get_current_user (reads access_token cookie, looks up the user
  in Mongo, returns UserPublic; 401 on any failure). require_role(*roles)
  factory for route dependencies. AuthForbiddenError (403, code="forbidden").
- api/v1/auth.py: new GET /auth/me returning the currently signed-in user.
- scripts/__init__.py: makes backend.scripts a package.
- scripts/seed_admin.py: CLI entry point. Reads ADMIN_EMAIL + ADMIN_PASSWORD
  from env / .env; creates an admin or promotes existing user. Validates
  password strength (>=10 chars, 1 letter, 1 digit). Loads .env via dotenv
  when available.
- tests/test_me_and_roles.py: /auth/me is 401 without a cookie or with
  garbage; require_role("admin") rejects user, accepts admin.

**How to seed the first admin**
1. Set MONGO_URI, ADMIN_EMAIL, ADMIN_PASSWORD in .env.
2. From project root:
       python -m backend.scripts.seed_admin
3. The CLI prints the user id; delete ADMIN_PASSWORD from .env afterwards.

**Design notes**
- /auth/me needs both Mongo AND valid access cookie. If Mongo is off, we
  cannot verify the user so we return 401 instead of trusting the JWT alone.
- require_role is composable: @router.get("/x", dependencies=[Depends(require_role("admin"))])
  OR as a function parameter: def h(user = Depends(require_role("admin")))
- The access_token cookie is auto-sent by the browser on every request to
  the same site, so protected endpoints need no explicit auth header.

---

## 2026-12-07 - Patch 22 (JWT cookies: login/refresh/logout)

**New dependency**
- pyjwt>=2.8

**Settings (new env vars)**
- JWT_ACCESS_SECRET (>= 32 chars; empty -> auth off)
- JWT_REFRESH_SECRET (same)
- ACCESS_TOKEN_TTL_SECONDS (default 900 = 15 min)
- REFRESH_TOKEN_TTL_SECONDS (default 604800 = 7 days)
- COOKIE_SECURE (bool, default false; true in prod)
- COOKIE_DOMAIN (string, default "" = no Domain attr)

**New files**
- db/repositories/sessions.py: create_pending, set_token_hash, get_active,
  revoke, revoke_all_for_user, ensure_indexes (TTL on expires_at).
- security.py now also has: create_access_token, create_refresh_token,
  decode_access_token, decode_refresh_token, hash_refresh_token (SHA-256).

**Updated**
- schemas/auth.py: added internal AuthTokens model.
- services/auth_service.py: issue_session, rotate_refresh, revoke_session;
  _require_db_and_jwt() guard that returns 503 when either Mongo or JWT
  secrets are not set.
- api/v1/auth.py: /login now sets httpOnly cookies (access_token at /,
  refresh_token at /api/v1/auth). New /auth/refresh and /auth/logout.
- lifespan.py: ensures the sessions index at startup.
- .env.example: documents JWT_* and COOKIE_* vars.
- tests/test_auth.py: added token roundtrip, cross-use rejection, secret
  length validation, and endpoint behaviour when cookies are missing.

**Design**
- Access token: short-lived (15 min) JWT with sub/email/role/type=access.
- Refresh token: 7-day JWT with sub/sid/type=refresh. The sid is the Mongo
  _id of a sessions row that stores SHA-256(refresh_token). A stolen DB
  cannot forge refresh tokens because only the hash is stored.
- Rotation on /refresh: verify JWT -> look up session by (sid, hash) ->
  revoke old session -> issue a new access + refresh pair tied to a new
  session row.
- /logout: revoke the session row and clear both cookies. Safe to call
  without a cookie.
- Cookies: httpOnly, SameSite=lax, Secure in prod, path=/ for access and
  /api/v1/auth for refresh (so it is only ever sent to auth endpoints).

---

## 2026-12-07 - Patch 21 (auth basics: register + login, no cookies yet)

**New dependencies**
- argon2-cffi>=23 (Argon2id password hashing)
- email-validator>=2 (EmailStr validation)

**New files**
- core/security.py: hash_password / verify_password (argon2 imported lazily so
  the module imports fine without the package).
- schemas/auth.py: RegisterRequest (min 10 chars, 1 letter + 1 digit),
  LoginRequest, UserPublic, AuthResponse. EmailStr guards the email field.
- services/auth_service.py: AuthUnavailableError (503), EmailExistsError (409),
  InvalidCredentialsError (401). register() creates "user" role only; admin is
  seeded, never registered. authenticate() returns generic "Incorrect email or
  password." on every failure (unknown email, inactive, wrong password); real
  reason goes to the log.
- api/v1/auth.py: POST /auth/register (201), POST /auth/login (200).
- tests/test_auth.py: schema rules, salted-hash check (skipped without argon2),
  endpoint 503 when Mongo off, 422 on bad payload.

**Updated files**
- db/repositories/users.py: find_by_email, exists_by_email, create (lowercased
  email + timestamps + role default "user" + status "active"), ensure_indexes
  (unique index on email).
- core/lifespan.py: now ensures users indexes alongside forecasts/observations.
- api/v1/__init__.py: mounts the auth router.
- requirements.txt: adds argon2-cffi and email-validator.

**Behaviour**
- No cookies yet: /auth/login returns {success, user}. Tokens arrive in Patch 22.
- Register path returns 503 when Mongo is off (we never silently "accept" a
  signup and lose it).
- Admin accounts cannot be created via /auth/register. The seed CLI lands
  in Patch 23.

---

## 2026-12-07 - Patch 20 (live observations to Mongo, CSV fallback)

**What changed**
- db/repositories/observations.py: upsert_many() (bulk upsert on region+timestamp
  with inserted/updated counts + latest_timestamp), list_by_region() with
  optional start/end/limit, ensure_indexes() (unique region+timestamp).
  pymongo is imported locally so the module stays importable without it.
- ml/history_provider.py: split into _load_cleaned_csv, _load_live_csv,
  _load_live_mongo, _rows_to_dataframe, _merge. Kept sync load_unified_history()
  (CSV+CSV) and added load_unified_history_async() (CSV cleaned + Mongo live
  when connected, CSV live otherwise).
- services/forecast_service.py: generate_forecast now uses the async unified
  history. Added check_forecast_readiness_async().
- services/history_service.py: upsert_history is now async; branches to
  _upsert_mongo (observations_repo) or _upsert_csv (existing atomic write).
  get_history_readiness is async and delegates to check_forecast_readiness_async.
- api/v1/history.py: awaits the async services directly (no more to_thread).

**Guarantees**
- MONGO_URI empty: POST /history writes to the CSV like before. /forecast
  reads CSV+CSV. Behaviour unchanged.
- MONGO_URI set: POST /history writes to the `observations` collection.
  /forecast reads cleaned CSV + Mongo live. The live CSV is no longer touched.
- Validation rules are identical in both paths (shared _validate_records).
- Unique (region, timestamp_utc) index prevents duplicates at the DB level.

---

## 2026-12-07 - Patch 19 (save forecasts + list history)

**What changed**
- schemas/forecast.py: ForecastResponse now carries forecast_id (null if Mongo off).
  Added ForecastSummary + ForecastListResponse for the history endpoint.
- db/repositories/forecasts.py: save(...) stores region, horizon_hours,
  model_version, first_timestamp_utc, payload, created_at, user_id. list_recent(...)
  reads newest first with optional region / user_id filter.
- services/forecast_service.py: after inference, saves the forecast when Mongo is
  connected and sets response.forecast_id. Never fails the request if save fails.
  New list_forecasts() returns an empty list when Mongo is off.
- api/v1/forecast.py: new GET /forecasts (query params: region, limit 1..200).
- tests/test_forecast_schema.py: adds tests for summary/list schemas, /forecasts
  empty-when-Mongo-off, and limit bounds validation.

**Guarantees**
- With MONGO_URI empty: /forecast still works; forecast_id is null; /forecasts
  returns {success:true, count:0, items:[]}.
- With Mongo on: every /forecast call stores one row; /forecasts lists them
  newest first.

---

## 2026-12-07 - Patch 18 (optional MongoDB layer)

**What it adds**
- backend/app/db/mongo.py: Motor client manager (connect / disconnect / is_connected / get_db).
- backend/app/db/repositories/: one file per collection.
    - users.py       -> find_by_email, create (used by future auth patch)
    - forecasts.py   -> save, ensure_indexes (indexes on user_id+created_at and region+created_at)
    - observations.py -> ensure_indexes (unique region + timestamp_utc, future CSV replacement)
- settings.py: new fields MONGO_URI (default empty) and MONGO_DB_NAME.
- lifespan.py: connects to Mongo at startup if MONGO_URI is set; ensures indexes; disconnects at shutdown.
- health.py: /ready now reports mongo_configured + mongo_connected.
- requirements.txt: adds motor>=3.5.
- .env.example: documents MONGO_URI (empty by default) and MONGO_DB_NAME.

**Rules**
- MongoDB is OPTIONAL. Empty MONGO_URI -> backend runs normally without a DB.
- If MONGO_URI is set but unreachable, we LOG and continue (CSV persistence still works).
- Routes and services never touch Mongo directly. They always go through repositories.

**Not changed in this patch**
- Forecasts are not yet saved to Mongo (next patch wires the forecast service to repositories.forecasts.save when Mongo is up).
- Live history is still a CSV; the observations collection is empty and indexed only.

---

## 2026-12-07 - Patches 02 through 17 (backend rewrite under backend/)

Status: code written and placed. Not yet run end-to-end (needs Python 3.12
install + pip install + model load). Verification steps at bottom.

### Patch 02 - requirements
- backend/requirements.txt: fastapi, uvicorn, pydantic v2, pydantic-settings,
  pandas, numpy, pyarrow, torch, transformers, granite-tsfm, pandera.
- backend/requirements-dev.txt: pytest, pytest-asyncio, httpx, ruff, mypy.
- backend/.python-version: 3.12.
- Loose lower bounds; freeze to a lock file after first clean install.

### Patch 03 - root config
- backend/.env.example: APP_ENV, LOG_LEVEL, HOST, PORT, ALLOWED_ORIGINS,
  DATA_DIR, MODELS_DIR, ACTIVE_MODEL_NAME, ACTIVE_REGION (+ future auth,
  mongo vars commented out).
- Project-level .gitignore: covers Python, venv, OS, env, data, mlruns,
  logs, model weights.
- backend/Dockerfile: python:3.12-slim; installs backend deps; copies
  backend/, the active model, and the two runtime CSVs; non-root user;
  uvicorn CMD.
- backend/README.md: run instructions + folder layout + link to this log.

### Patches 04-07 - ML modules moved
- Copied src/inference/model_loader.py        -> backend/app/ml/loader.py
- Copied src/inference/predictor.py            -> backend/app/ml/predictor.py
- Copied src/inference/preprocessing.py        -> backend/app/ml/preprocessing.py
- Copied src/inference/history_provider.py     -> backend/app/ml/history_provider.py
- src/inference/ is left in place; backend/ does not import from it.

### Patch 08 - central settings
- backend/app/core/settings.py: pydantic-settings reading .env from project root.
- Exposes paths: active_model_path, active_region_history_csv,
  live_history_csv, weather_climatology_csv.
- All four ML modules were overlaid to call get_settings() instead of
  computing Path(__file__)... at module load time.

### Patch 09 - structured logging
- backend/app/core/logging.py: JSON-ish line format to stdout.
- configure_logging(level) is idempotent; called from main.py at import.
- print() statements removed from loader.py.

### Patch 10 - error envelope
- backend/app/core/errors.py: AppError base + InsufficientHistoryError,
  DatasetNotFoundError, ModelLoadError, ValidationError.
- Handlers for AppError, StarletteHTTPException, RequestValidationError,
  and unhandled Exception. All return {"code","message","details?"}.
- Registered on the FastAPI app in main.py.

### Patch 11 - lifespan + startup warm-up
- backend/app/core/lifespan.py: loads the model ONCE at startup and
  stashes (model, device) on app.state. Previous code lazily loaded on
  first request.

### Patch 12 - schemas + services + routes
- schemas/common.py:   ErrorEnvelope
- schemas/forecast.py: ForecastResponse, ForecastPoint, ForecastQuantiles
- schemas/history.py:  HourlyObservation, HistoryIngestionRequest,
                       HistoryIngestionResponse, HistoryReadinessResponse
- schemas/region.py:   Region
- services/forecast_service.py: async; uses asyncio.to_thread to load the
  CSV and to run the model; raises InsufficientHistoryError on < 512
  continuous hourly observations. Response includes model_version and
  weather_source.
- services/history_service.py: CSV persistence kept for now; raises
  ValidationError consistently.
- services/region_service.py: stub returning the active region only.
- All three routes now use pydantic response_model and run through
  services that honor the error envelope.

### Patch 13 - new main.py + CORS
- backend/app/main.py: title/description/version, CORSMiddleware reading
  ALLOWED_ORIGINS from settings, exception handlers registered,
  api_v1_router mounted at /api/v1, root "/" returns a small landing payload.
- Run with:  uvicorn backend.app.main:app --reload
- NOTE: src/api/ NOT deleted (safety guardrail). Manually remove with:
    rmdir /s /q "src\api"
  after you have verified the new backend serves /forecast correctly.

### Patch 14 - split /health
- /api/v1/health/live  -> liveness (process up).
- /api/v1/health/ready -> readiness (model loaded AND data CSV reachable).

### Patch 15 - quantile bands + model_version
- predictor.py reads any of three possible attribute names on the model
  output (quantile_preds / multi_quantile_outputs / quantile_outputs)
  and attaches q10..q90 columns when the shape matches [horizon, 9].
- forecast_service.py passes them through to ForecastResponse.
- registry.py returns the versioned string "<model_name>@<sha256[:8]>".

### Patch 16 - async forecast
- /forecast handler is async def.
- Service offloads load_unified_history AND predict_demand via
  asyncio.to_thread so the event loop stays responsive.

### Patch 17 - first tests
- backend/tests/conftest.py: TestClient fixture + monkeypatch load_model
  so the lifespan does not try to import torch or load the real model
  during test collection.
- tests/test_health.py:           /health/live, /health/ready, root.
- tests/test_forecast_schema.py:  horizon validation + response model.
- tests/test_history_schema.py:   observation validation (timezone, bounds,
  extras forbidden), batch limits.
- tests/test_regions.py:          /regions lists the active region.
- tests/test_errors.py:           404 + validation errors use the envelope.
- Full torch-based end-to-end test is left for a later patch (needs the
  model wheel install).

---

## How to verify (run from project root)

1. Install Python 3.12 if you don't have it.
2. py -3.12 -m venv .venv
3. .\.venv\Scripts\Activate.ps1
4. python -m pip install --upgrade pip
5. pip install -r backend\requirements.txt
6. pip install -r backend\requirements-dev.txt
7. copy backend\.env.example .env
8. pytest backend/tests -q      # tests must pass (no model load)
9. uvicorn backend.app.main:app --reload
10. In another terminal:
    curl http://localhost:8000/api/v1/health/live
    curl http://localhost:8000/api/v1/health/ready
    curl http://localhost:8000/api/v1/forecast

If step 5 fails on "granite-tsfm", install from source:
    pip install git+https://github.com/ibm-granite/granite-tsfm.git

---

## 2026-12-07 - Phase 1 audit + Patch 01

**Decision - market/data framing.** Option A. We keep the US EIA cities,
demo on Columbus (our fine-tuned region), and tell the panel plainly
that accessible Pakistani operator data was not available. The
fine-tuned Granite model stays as the forecasting backbone.

**Decision - folder layout.** New top-level backend/ holds everything
the live server runs. Offline training/evaluation code stays under src/.
Data stays under data/. Model weights stay under models/.

**Patch 01 - scaffold.** Created the empty backend/ folder tree and
placeholder files. Each file has a one-line docstring saying what its
job is and which patch will fill it. The currently running server
(src/api/, src/inference/) is UNCHANGED. Nothing was moved or deleted.