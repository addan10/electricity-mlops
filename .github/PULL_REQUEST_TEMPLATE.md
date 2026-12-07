## Summary

<!-- One or two sentences. What changed and why. -->

## Screenshots / recording

<!-- UI changes: attach a before/after screenshot or a short clip.
     API changes: paste the Swagger diff or an example response. -->

## Tests added / updated

- [ ] Unit (`pytest backend/tests` / `pnpm test:unit`)
- [ ] E2E (`pnpm test:e2e`) - only if the UI flow changed
- [ ] Not applicable (please justify below)

## Docs updated

- [ ] `docs/PROJECT_LOG.md` - one entry per logical patch
- [ ] `docs/01_AUDIT_REPORT.md` - only if a loophole is closed or added
- [ ] `backend/README.md` / `frontend/README.md` - only if run / install steps changed

## Honesty check

- [ ] No fake metrics, no simulated data presented as real.
- [ ] Any new "supply" / "gap" value is labeled as simulated.
- [ ] Any new prediction interval is a real model output, not a hand-drawn band.

## Breaking changes

<!-- Any env var renames, schema changes, or route changes the team needs
     to know about. Leave blank if none. -->

## Rollout / rollback

<!-- For backend changes: how to deploy, how to roll back. For data-touching
     changes: migration plan + safety steps. -->