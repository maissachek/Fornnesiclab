# ForensiLab

Hybrid digital forensics investigation and simulation platform. An academic Master 2 Cybersecurity project.

> **Educational use only.** ForensiLab is for controlled investigations using authorised demonstration evidence.
> Every analysis result is labelled **REAL** (computed from an uploaded file) or **SIMULATED** (from a fictional
> educational scenario). Simulated data is never presented as real forensic evidence. Do not use it for real cases.

## What it does

- **Cases** with a status workflow, priorities, archiving and a hash-chained audit trail.
- **Evidence** upload with a server-computed **SHA-256**, an append-only **chain of custody** and strict upload
  validation (allow-list, magic bytes, executables refused).
- **Integrity verification**: `MATCH` / `MISMATCH` / `NOT VERIFIED`, with the reminder that a match does not prove
  authenticity. Tampering with a stored file is detected, and analysis refuses to run on it.
- **Hybrid analysis**: real, read-only extractors (file metadata, ZIP inventory, MBR/GPT partitions, image headers,
  CSV/JSON/log summary) next to two **fictional scenarios** (USB data exfiltration, phishing credential theft),
  always labelled and kept apart.
- **Timeline** of real and simulated events, with a network-proximity view that says it shows timing only.
- **Findings and hypotheses** that keep observation, interpretation, conclusion and hypothesis apart.
- **PDF reports** (ReportLab) with a separate, marked section for simulated material.
- Roles: **Administrator**, **Investigator**, **Student / Trainee**; Argon2id passwords, short-lived JWT access tokens
  held in memory, rotating httpOnly refresh cookie, rate limiting.

## Status

All seven planned phases are implemented and tested on a single machine (uvicorn and Vite, with **either SQLite or PostgreSQL**):

| Check | Result |
|-------|--------|
| Backend tests (Pytest, real databases) | 194 passed on SQLite, 194 passed on PostgreSQL |
| Frontend tests (Vitest + Testing Library) | 49 passed; typecheck and production build succeed |
| End-to-end (Playwright, real stack, nothing mocked) | 15 passed on SQLite, 15 passed on PostgreSQL |
| `pip-audit`, `npm audit`, `bandit -ll` | no findings (on the day they were run) |

**Not verified:** Windows (everything was run on Linux), and the Docker Compose stack was syntax-checked (`docker compose config`) but never started, because
no Docker daemon was available while building. See `docs/security.md` for the full list of known limitations.

## Quick start (this computer only, one command)

```bash
python run_local.py        # Windows: python run_local.py  or double-click start.bat
```
It sets everything up on the first run (SQLite, no database server to install; Node.js 22 is needed once to build the
interface), prints the administrator password once, and serves the app on <http://127.0.0.1:8000> (this computer only).

## Manual setup (two terminals, hot reload)

```bash
cp .env.example .env            # then replace SECRET_KEY (see docs/installation.md); SQLite is the default
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
python -m app.cli create-admin --email you@example.test --name "Your Name"   # prints a password once
python -m app.cli seed-demo                                                  # optional demo accounts and cases
uvicorn app.main:app --reload --port 8000
# new terminal
cd frontend && npm ci && npm run dev                                         # http://localhost:5173
```

PostgreSQL, Windows PowerShell commands, Docker instructions and troubleshooting are in [`docs/installation.md`](docs/installation.md).

## Documentation

| File | Contents |
|------|----------|
| [`docs/architecture.md`](docs/architecture.md) | layers, REAL/SIMULATED rule, lifecycles, design decisions |
| [`docs/database.md`](docs/database.md) | tables, constraints, triggers, hash chains, backups |
| [`docs/api.md`](docs/api.md) | conventions, error codes, endpoints, role matrix |
| [`docs/security.md`](docs/security.md) | protections **and known limitations** |
| [`docs/testing.md`](docs/testing.md) | how to run each test layer, what is and is not covered |
| [`docs/user-guide.md`](docs/user-guide.md) | step-by-step walkthrough for users |
| [`docs/installation.md`](docs/installation.md) | configuration, local and Docker setup |
| [`docs/development.md`](docs/development.md) | conventions, adding scenarios and migrations |

## Layout

```
backend/    FastAPI app, Alembic migrations, tests
frontend/   React + TypeScript app, Vitest tests, Playwright e2e
scenarios/  Fictional educational scenarios (JSON)
docs/       Documentation
docker-compose.yml, .env.example
```
