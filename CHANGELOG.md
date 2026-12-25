# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Engineering hardening. No change to the de-identification logic, the evaluation
harness, or the measured results.

### Added
- GitHub Actions CI (`.github/workflows/ci.yml`) with three jobs: Python
  (ruff + mypy + pytest), frontend (lint + typecheck + unit tests + build), and
  Cypress end-to-end against the full stack.
- Ruff and mypy configuration in `pyproject.toml`, and `pytest-cov` with a
  coverage floor of 85% (currently 91% on the unit-tested library).
- Frontend `lint` and `typecheck` npm scripts.
- Frontend **unit tests** with Vitest + Testing Library (`api` client error
  handling, the `chunk` span-splitter, and the login page), run in CI.
- **Structured JSON logging** for the service (`service/logging_config.py`): a
  request-trace middleware with an `X-Request-ID` header and operational logs,
  isolated from uvicorn and carrying no PHI.
- **OpenAPI polish**: tags, per-endpoint summaries, richer API metadata
  (contact, license, description) and typed response models for the health,
  egress and SSN-reveal endpoints.
- **`MODEL_CARD.md`** for the `deid-roberta` detector (intended use, per-set
  evaluation, limitations, ethical considerations).
- **Dockerized full-stack dev environment** (`compose.yaml` + `Dockerfile.dev`,
  `make docker-dev`): backend + frontend with hot reload on one network.
- `.editorconfig`, `.pre-commit-config.yaml`, `CONTRIBUTING.md`, and status
  badges in the README.

### Changed
- Rewrote the Cypress end-to-end suite to exercise the current app (the
  de-identification studio, and role-based access with audited SSN reveal), and
  consolidated Cypress under `frontend/`.
- Extracted the pure `chunk` span-splitter out of `DeidStudio.tsx` into
  `src/lib/chunk.ts` so it can be unit-tested directly.
- The Vite dev proxy target is now overridable via `VITE_PROXY_TARGET` (used by
  the Docker dev stack); it still defaults to the local backend.
- Added the handful of missing type annotations and resolved all ruff findings
  so both tools pass clean; behaviour is unchanged.

### Fixed
- The end-to-end suite was effectively dead code: the specs drove a removed UI
  (`/dashboard`, `placeholder="Username"`, an "Add Patient" form), and the
  tooling it depended on — ESLint, `typescript-eslint`, Cypress and
  `@testing-library/cypress` — was used but never declared in `package.json`.

## [0.1.0]

- Initial release: rule, transformer (RoBERTa) and LLM PHI redactors; a
  safety-weighted evaluation harness (leak rate, F2, held-out-vocabulary and
  adversarial sets); a fail-closed egress guard and hash-chained audit log; and
  a FastAPI + React patient-intake application with bcrypt/JWT auth and
  encryption at rest.
