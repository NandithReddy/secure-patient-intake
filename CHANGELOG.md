# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Engineering hardening. No change to the de-identification logic, the evaluation
harness, or the measured results.

### Added
- GitHub Actions CI (`.github/workflows/ci.yml`) with three jobs: Python
  (ruff + mypy + pytest), frontend (lint + typecheck + build), and Cypress
  end-to-end against the full stack.
- Ruff and mypy configuration in `pyproject.toml`, and `pytest-cov` with a
  coverage floor of 85% (currently 91% on the unit-tested library).
- Frontend `lint` and `typecheck` npm scripts.
- `.editorconfig`, `.pre-commit-config.yaml`, `CONTRIBUTING.md`, and status
  badges in the README.

### Changed
- Rewrote the Cypress end-to-end suite to exercise the current app (the
  de-identification studio, and role-based access with audited SSN reveal), and
  consolidated Cypress under `frontend/`.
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
