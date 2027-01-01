# CLAUDE.md

Guidance for Claude Code in this repo. Four Spring Boot services behind a Gateway (BFF), with Keycloak as the only login. The [README](README.md) covers what it is and how to run it.

**This repo is public.** Never commit secrets, personal details, local machine paths or interview drill notes (`tasks/**/drill.md` is git-ignored).

## Where things are

| Need | Look in |
|---|---|
| What to build next, and why in that order | [docs/roadmap.md](docs/roadmap.md) |
| Requirements and done criteria per project (`#01`–`#05`) | [docs/requirements/](docs/requirements/README.md) |
| How the system works | [docs/architecture.md](docs/architecture.md), [docs/services/](docs/services/) |
| Run, test, format, CI | [docs/development.md](docs/development.md) |
| Set up a new computer (`python3 e2e/run.py setup`), test the full flow yourself (`python3 e2e/run.py`) | [e2e/README.md](e2e/README.md) |
| Decisions and the ADR rules | [docs/adr/README.md](docs/adr/README.md) |
| Threats and the update rules | [docs/threat-model/README.md](docs/threat-model/README.md) |
| Open review findings and bugs | [.review/](.review/README.md) |
| Task records | [tasks/README.md](tasks/README.md) |

All planning and records for this project live here, not in another repo.

## Rules

- **Steps are sequential.** Work only on the current step in the roadmap. Skip "stretch" phases unless asked.
- **Tasks are gated.** Backend work goes through `/task-workflow`: analysis, plan, patch, close. Stop for approval after each stage.
- **Frontend (step 6b):** Claude writes it, with short notes that explain the choices.
- **No new `@Transactional`** (ADR-0015). Record failures as state.
- **Order status** changes only through its action endpoints (ADR-0016).
- **Security rules fail closed.** The owner always comes from the token's `sub`; another user's data answers `404`.
- **Every security fix** needs a test that proves it and an updated risk register row in the same PR.
- **Accepted ADRs** are not rewritten. Write a new one that supersedes it.
- **Before committing,** ask. Work on a branch and merge by PR into `main`.

## `#N` can mean two things

`#01`–`#05` with a leading zero is a project in `docs/requirements/`. `#1`, `#18`, `#30` is a review finding. A pull request is always written `PR #N`.
