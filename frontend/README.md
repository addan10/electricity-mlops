# Electricity Demand Forecasting - Frontend

Next.js 15 App Router + TypeScript + Tailwind CSS v4. Talks to the FastAPI
backend over fetch with `credentials: "include"` for cookie-based auth.

## Setup (first time)

```powershell
cd frontend
pnpm install
copy .env.example .env.local
# edit .env.local only if your backend URL is not http://localhost:8000/api/v1
pnpm dev
```

Open http://localhost:3000.

For the data to load on the landing page, the backend must be running:

```powershell
# in a separate terminal, from the project root
uvicorn backend.app.main:app --reload
```

## Tests

```powershell
# Fast unit tests (Vitest + jsdom + Testing Library)
pnpm test:unit

# Watch mode
pnpm test

# End-to-end smoke (Playwright; auto-starts pnpm dev on :3000)
pnpm test:e2e
```

Unit tests cover the typed API client, the auth zod schemas, and the
`cn()` helper. E2E tests smoke-test the landing page, auth routing, and
the honest "feature not available" state on forgot-password.

## Folder layout

```
frontend/
â”œâ”€â”€ app/
â”‚   â”œâ”€â”€ layout.tsx              root shell + AuthProvider + Toaster
â”‚   â”œâ”€â”€ page.tsx                landing: Hero + RegionsList + Footer
â”‚   â”œâ”€â”€ globals.css             Tailwind v4 + theme tokens
â”‚   â”œâ”€â”€ (auth)/                 public auth routes
â”‚   â””â”€â”€ (app)/                  protected routes behind auth
â”œâ”€â”€ components/
â”‚   â”œâ”€â”€ auth/                   AuthProvider, login/register forms, user menu
â”‚   â”œâ”€â”€ charts/                 Recharts: history line + combined forecast
â”‚   â”œâ”€â”€ dashboard/              KPI grid
â”‚   â”œâ”€â”€ forecast/               forecast runner
â”‚   â”œâ”€â”€ historical/             historical explorer picker + view
â”‚   â”œâ”€â”€ layout/                 topbar
â”‚   â”œâ”€â”€ motion/                 PageTransition, Reveal, Stagger, CountUp
â”‚   â”œâ”€â”€ sections/               landing page sections (Hero, RegionsList, Footer)
â”‚   â””â”€â”€ ui/                     shadcn primitives (button, card, form, ...)
â”œâ”€â”€ lib/
â”‚   â”œâ”€â”€ api.ts                  typed fetch client (ApiError + helpers)
â”‚   â”œâ”€â”€ auth-schemas.ts         zod schemas
â”‚   â”œâ”€â”€ types.ts                TS types mirroring backend schemas
â”‚   â””â”€â”€ utils.ts                cn() helper
â”œâ”€â”€ middleware.ts               soft cookie-presence gate
â”œâ”€â”€ tests/
â”‚   â”œâ”€â”€ setup.ts                jest-dom matchers for Vitest
â”‚   â”œâ”€â”€ unit/                   Vitest tests
â”‚   â””â”€â”€ e2e/                    Playwright specs
â”œâ”€â”€ public/
â”œâ”€â”€ package.json
â”œâ”€â”€ tsconfig.json
â”œâ”€â”€ next.config.ts
â”œâ”€â”€ postcss.config.mjs
â”œâ”€â”€ vitest.config.ts
â”œâ”€â”€ playwright.config.ts
â””â”€â”€ .env.example
```