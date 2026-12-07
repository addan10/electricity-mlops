# Architecture Decision Records

Short docs that capture *why* we made an architectural choice, written
at the time we made it.

## Format

Each ADR follows:

1. **Title** - one line.
2. **Status** - Proposed / Accepted / Deprecated / Superseded by NNNN.
3. **Context** - the situation that forced a decision.
4. **Decision** - what we chose.
5. **Consequences** - what we gained and the cost we accepted.
6. **Alternatives considered** - the paths NOT taken.

Keep each ADR under two pages.

## Index

- [0001 - Use IBM Granite TTM R3 as the primary forecaster](./0001-granite-ttm.md)
- [0002 - MongoDB is optional; CSV fallback stays supported](./0002-mongo-optional.md)
- [0003 - JWT in httpOnly cookies, not Authorization headers](./0003-jwt-cookies.md)
- [0004 - Next.js App Router with server components](./0004-nextjs-app-router.md)
- [0005 - Pitch Pakistani private operators; train on US EIA data](./0005-pakistani-pitch-us-training.md)