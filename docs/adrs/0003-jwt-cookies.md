# ADR-0003: JWT in httpOnly cookies, not Authorization headers

## Status

Accepted - 2026-12-07.

## Context

The frontend is a browser SPA; the backend is a FastAPI service on a
different origin during local dev. We need a session mechanism that:

- survives a page reload (no silent logouts),
- is not reachable by malicious JavaScript on the page (XSS defence),
- works with FastAPI's existing dependency / Pydantic patterns,
- supports short-lived access tokens with explicit rotation.

## Decision

Use two JWTs in cookies:

- `access_token` (15 min) at `path=/`, `HttpOnly`, `SameSite=Lax`,
  `Secure` in production. Sent on every request. Verified by the
  `get_current_user` dependency.
- `refresh_token` (7 days) at `path=/api/v1/auth`, same flags. Only
  sent to the auth endpoints. The server stores `SHA-256(refresh_token)`
  in the `sessions` collection; the raw token never touches Mongo.
- On `/auth/refresh` we **rotate**: revoke the old session row, issue
  a fresh access + refresh pair tied to a new session. A stolen
  refresh token is therefore usable at most once.

## Consequences

**We get:**

- XSS in the page cannot read the token - `HttpOnly` blocks `document.cookie`.
- A Mongo leak cannot forge refresh tokens - only the hash is stored.
- Rotation means a stolen token becomes useless on first legitimate
  refresh.
- `SameSite=Lax` blocks cross-site CSRF on state-changing requests
  without needing a separate CSRF token for the usual flows.

**We accept:**

- Cookies travel on every request to the same origin; ~200 extra bytes
  per request vs an Authorization header on only auth-sensitive routes.
- Logout needs TWO actions: revoke the session row AND clear both
  cookies. Our `/auth/logout` does both best-effort and returns 200
  even when the cookie is already missing.
- The refresh cookie's path scope (`/api/v1/auth`) means an attacker
  with XSS cannot even force-send the refresh token to arbitrary routes.

## Alternatives considered

- **Access token in localStorage, no refresh.** Rejected: localStorage
  is readable by any script on the page; XSS would steal the token
  immediately. This is the single most common SPA auth mistake.
- **Access token in a cookie, long-lived (hours/days).** Rejected:
  short-lived access + rotating refresh limits the blast radius of a
  stolen cookie to 15 minutes.
- **Session cookies + server-side session store.** Legit; needs Redis
  or similar for scale. Rejected to keep the backend self-contained
  (Mongo is already optional; we did not want a second required infra).
- **OAuth / OIDC provider.** Overkill for an FYP; adds a third-party
  dependency and a lot of ceremony for a tiny user set.