# Contributing

Thanks for taking a look. This is a portfolio project, but it is held to the
standard of something that could be maintained: the checks below run on every
push and pull request, and the `main` branch is expected to stay green.

## Setup

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'          # library + lint/type/test tooling
cd frontend && npm install       # frontend + Cypress
```

Optionally install the git hooks that mirror CI:

```bash
pip install pre-commit && pre-commit install
```

## The checks

Run these before opening a pull request — they are exactly what CI runs.

| Area | Command | What it enforces |
|---|---|---|
| Python lint | `ruff check deid service scripts tests` | style, imports, common bugs |
| Python types | `mypy` | type correctness on `deid/` and `service/` |
| Python tests | `pytest` | 197 tests + a coverage floor (85%) |
| Frontend lint | `npm run lint` (in `frontend/`) | ESLint, React rules |
| Frontend types | `npm run typecheck` | `tsc` in strict mode |
| Frontend unit | `npm run test:run` | Vitest (jsdom) |
| Frontend build | `npm run build` | the production bundle compiles |
| End-to-end | `npm run cypress:run` | the full stack, see below |

### Running the end-to-end tests

Cypress drives the real UI against the real API, so both must be up:

```bash
# terminal 1
uvicorn service.main:app --port 8000
# terminal 2
cd frontend && npm run dev          # Vite proxies /api to :8000
# terminal 3
cd frontend && npm run cypress:run
```

### Running everything in Docker

If you would rather not install Python and Node locally:

```bash
docker compose up --build        # backend + frontend, hot-reloading → :5173
```

## Conventions

- **Keep the evaluation harness honest.** The metrics, the `PhiSpan` dataclass,
  and the scorer are deliberately detector-agnostic — that is the only reason
  the redactor comparison means anything. Change them with great care.
- **`--n-synth` must match between training and evaluation.** The synthetic
  corpus is a deterministic prefix sequence; a mismatch silently contaminates
  the test split. `tests/test_no_contamination.py` guards this.
- **Never commit the n2c2 corpus** or anything derived from it (including trained
  checkpoints). Its Data Use Agreement forbids redistribution; `data/` and
  `models/` are gitignored.
- **The `llm` redactor transmits note text off-machine.** It exists only inside
  the eval harness and must never reach the serving path.

## Pull requests

Branch off `main`, keep the checks green, and describe *why* the change is
needed — the diff already shows the *what*.
