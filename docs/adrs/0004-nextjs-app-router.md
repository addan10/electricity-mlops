# ADR-0004: Next.js App Router with server components by default

## Status

Accepted - 2026-12-07.

## Context

The frontend needs:

- Protected and public routes with clean file-based routing.
- Server-side data fetching so the landing page's regions load
  without a client spinner.
- An easy path to deploy on Vercel if we choose to later.
- Middleware for cookie-based auth gating (soft redirect to /login).

Next.js 15 offers two routing systems: the legacy Pages Router and the
App Router. The project started from a `pnpm dlx create-next-app`
scaffold with the App Router enabled.

## Decision

Use the Next.js 15 App Router with React 18:

- Route groups:
  - `app/(auth)/` holds login, register, forgot (centered-card layout).
  - `app/(app)/` holds the authenticated dashboard, historical, forecast,
    and admin pages (topbar layout + auth guard).
- Server components by default. Only files with `"use client"` are
  shipped to the browser.
- A single soft-auth `middleware.ts` at the frontend root. Checks for
  the presence of the `access_token` cookie; redirects accordingly.
  The backend remains the source of truth on token validity.
- `AuthProvider` is a client component that wraps every page and calls
  `/auth/me` on mount to hydrate the current user.

## Consequences

**We get:**

- The regions grid on the landing page renders server-side; no client
  spinner for first paint.
- Nested layouts without prop drilling: `app/(app)/layout.tsx` runs
  the auth check once; every protected page inherits it.
- Zero-config streaming and suspense boundaries for below-the-fold data.

**We accept:**

- Mixed server/client mental model. A client component's children
  (passed via the `children` prop) can be server components, but you
  cannot `import` a server component from a `"use client"` module.
  We document this in the component files that matter.
- `useSearchParams` must sit under a `<Suspense>` boundary. We wrap
  the login form in Suspense in `app/(auth)/login/page.tsx`.
- Testing: pure browser unit tests see only the client components,
  which is usually what we want. Full e2e via Playwright covers the
  server-rendered paths.

## Alternatives considered

- **Pages Router.** Simpler mental model; the Next team is still
  shipping features for it, so it's not dead. Rejected because the
  App Router's server components + layouts remove a lot of our hand-
  written wrapping, and new projects should match where the ecosystem
  is heading.
- **Plain React + Vite SPA.** Rejected: no file-system routing, no
  SSR, we would have to reimplement middleware, and Vercel deploys
  would need our own server.
- **Remix / Tanstack Router / SvelteKit.** All reasonable; rejected
  only because the team has more React experience than any of these,
  and Next.js has the biggest hiring pool if the project continues
  past the FYP.
- **Next.js with everything as client components.** Rejected: throws
  away the biggest performance feature (server-side data fetching)
  and complicates deploy. We did it correctly.