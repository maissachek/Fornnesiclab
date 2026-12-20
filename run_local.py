#!/usr/bin/env python3
"""Run ForensiLab on this computer only, with one command:  python run_local.py

First run: creates .env (with a random SECRET_KEY), a Python virtual environment, installs the
dependencies, builds the web interface, creates the SQLite database and an administrator account.
Next runs: just starts the server.

Everything listens on 127.0.0.1 (this computer only) and ONE process serves both the API and the
interface, so there is a single address: http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import hashlib
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import venv
import webbrowser
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
ENV_FILE = ROOT / ".env"
VENV = BACKEND / ".venv"
HOST = "127.0.0.1"


def say(message: str) -> None:
    print(f"[ForensiLab] {message}", flush=True)


def fail(message: str) -> NoReturn:
    print(f"\n[ForensiLab] ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(cmd: list[str | Path], cwd: Path, env: dict[str, str] | None = None) -> None:
    result = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env)
    if result.returncode != 0:
        fail(f"command failed ({result.returncode}): {' '.join(str(c) for c in cmd)}")


def ensure_env_file() -> None:
    if not ENV_FILE.exists():
        shutil.copyfile(ROOT / ".env.example", ENV_FILE)
        say("Created .env from .env.example")
    text = ENV_FILE.read_text(encoding="utf-8")
    lines = text.splitlines()
    changed = False
    for index, line in enumerate(lines):
        value = line.split("=", 1)[1].strip() if line.startswith("SECRET_KEY=") else ""
        if line.startswith("SECRET_KEY=") and (value.upper().startswith("CHANGE_ME") or len(value) < 32):
            lines[index] = f"SECRET_KEY={secrets.token_urlsafe(48)}"
            changed = True
    if changed:
        ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
        say("Generated a random SECRET_KEY in .env")


def ensure_backend() -> None:
    if not venv_python().exists():
        say("Creating the Python environment (backend/.venv) ...")
        venv.EnvBuilder(with_pip=True).create(VENV)
    requirements = BACKEND / "requirements.txt"
    marker = VENV / ".requirements.sha256"
    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()
    if not marker.exists() or marker.read_text() != digest:
        say("Installing backend dependencies (first run takes a minute) ...")
        run([venv_python(), "-m", "pip", "install", "--quiet", "-r", requirements], BACKEND)
        marker.write_text(digest)


def ensure_frontend(rebuild: bool) -> None:
    index = FRONTEND / "dist" / "index.html"
    if index.exists() and not rebuild:
        return
    npm = shutil.which("npm")
    if npm is None:
        fail("Node.js is required to build the web interface once. Install Node.js 22 from nodejs.org, then run this again.")
    if not (FRONTEND / "node_modules").exists():
        say("Installing frontend dependencies (npm ci) ...")
        run([npm, "ci", "--no-audit", "--no-fund"], FRONTEND)
    say("Building the web interface ...")
    run([npm, "run", "build"], FRONTEND)


def backend_env() -> dict[str, str]:
    env = dict(os.environ)
    env["SERVE_FRONTEND"] = "true"
    env.setdefault("APP_ENV", "development")
    # The page and the API share one origin, so cross-origin access is not needed.
    env.setdefault("CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000")
    return env


def migrate(env: dict[str, str]) -> None:
    say("Preparing the database (alembic upgrade head) ...")
    run([venv_python(), "-m", "alembic", "upgrade", "head"], BACKEND, env)


def user_count(env: dict[str, str]) -> int:
    code = (
        "from sqlalchemy import func, select\n"
        "from app.database.session import get_session_factory\n"
        "from app.models.user import User\n"
        "with get_session_factory()() as db:\n"
        "    print(db.scalar(select(func.count()).select_from(User)))\n"
    )
    result = subprocess.run(
        [str(venv_python()), "-c", code], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    if result.returncode != 0:
        fail("could not read the database:\n" + result.stderr[-800:])
    return int(result.stdout.strip().splitlines()[-1])


def create_admin(env: dict[str, str], email: str, demo: bool) -> None:
    say("No users yet: creating the administrator account.")
    print("-" * 60)
    run(
        [venv_python(), "-m", "app.cli", "create-admin", "--email", email, "--name", "Administrator"],
        BACKEND,
        env,
    )
    if demo:
        run([venv_python(), "-m", "app.cli", "seed-demo"], BACKEND, env)
    print("-" * 60)
    print("COPY THE PASSWORD ABOVE NOW: it is shown only once and is not stored anywhere readable.")
    print("-" * 60)


def open_browser_when_ready(url: str) -> None:
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{url}/api/v1/health/ready", timeout=2) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(0.5)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ForensiLab locally (this computer only).")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--email", default="admin@example.test", help="email of the first administrator")
    parser.add_argument("--demo", action="store_true", help="also create demo accounts and cases (first run)")
    parser.add_argument("--rebuild", action="store_true", help="rebuild the web interface")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    if sys.version_info < (3, 11):
        fail(f"Python 3.11 or newer is required (3.13 recommended); this is {sys.version.split()[0]}.")

    if os.name == "nt" and len(str(ROOT)) > 70:
        say(f"WARNING: this folder path is long ({len(str(ROOT))} characters). Windows 10 limits paths to 260 characters "
            "and npm can fail. If the build fails, move the folder to something short such as C:\\ForensiLab.")
    ensure_env_file()
    ensure_backend()
    ensure_frontend(args.rebuild)
    env = backend_env()
    migrate(env)
    if user_count(env) == 0:
        create_admin(env, args.email, args.demo)

    url = f"http://{HOST}:{args.port}"
    say(f"Open {url}   (Ctrl+C to stop; this computer only)")
    if not args.no_browser:
        threading.Thread(target=open_browser_when_ready, args=(url,), daemon=True).start()
    try:
        subprocess.run(
            [str(venv_python()), "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(args.port)],
            cwd=BACKEND,
            env=env,
        )
    except KeyboardInterrupt:
        pass
    say("Stopped.")


if __name__ == "__main__":
    main()
