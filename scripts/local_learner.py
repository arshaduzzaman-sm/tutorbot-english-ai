#!/usr/bin/env python3
"""Creates the local learner account that the app signs you in to when AUTH_MODE=local (the default).

No email, name or password is asked from you. The password is random, made once per computer, and kept in .env
and apps/web/.env.local (both git-ignored). Only the web server reads it, never the browser. Safe to run often:
it creates the account when it is missing and resets its password to the one in .env.

Uses the local Supabase admin API with the service key printed by `supabase status` (the key is not stored).
"""

from __future__ import annotations

import json
import secrets
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EMAIL = "learner@tutorbot.local"
ENV_FILES = (ROOT / ".env", ROOT / "apps" / "web" / ".env.local")


def read_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    out: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, _, value = line.partition("=")
            out[key.strip()] = value.strip()
    return out


def set_env(path: Path, key: str, value: str) -> None:
    """Sets key=value in an env file, replacing an existing line. The file keeps its other lines."""
    if not path.exists():
        return
    lines = path.read_text().splitlines()
    for i, line in enumerate(lines):
        if line.startswith(f"{key}="):
            lines[i] = f"{key}={value}"
            break
    else:
        lines += ["", "# Local learner (AUTH_MODE=local): random, made by scripts/local_learner.py. Keep it secret.",
                  f"{key}={value}"]
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o600)


def request(method: str, url: str, key: str, body: dict[str, object] | None = None) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("apikey", key)
    req.add_header("Authorization", f"Bearer {key}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310 (local Supabase URL)
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"null")


def main() -> int:
    env = read_env(ENV_FILES[0])
    if env.get("AUTH_MODE", "local") == "accounts":
        print("  AUTH_MODE=accounts: no local learner needed (people register and log in).")
        return 0

    password = env.get("LOCAL_LEARNER_PASSWORD") or secrets.token_urlsafe(32)
    for path in ENV_FILES:
        if read_env(path).get("LOCAL_LEARNER_PASSWORD") != password:
            set_env(path, "LOCAL_LEARNER_PASSWORD", password)

    try:
        status = json.loads(subprocess.run(["supabase", "status", "-o", "json"], check=True,  # noqa: S607
                                           capture_output=True, text=True).stdout)
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError):
        print("Supabase is not running. Run: make start", file=sys.stderr)
        return 1
    base, key = status["API_URL"].rstrip("/"), status["SERVICE_ROLE_KEY"]

    code, users = request("GET", f"{base}/auth/v1/admin/users?page=1&per_page=1000", key)
    if code != 200 or not isinstance(users, dict):
        print(f"Could not list accounts (HTTP {code}).", file=sys.stderr)
        return 1
    existing = next((u for u in users.get("users", []) if u.get("email") == EMAIL), None)
    if existing:
        code, _ = request("PUT", f"{base}/auth/v1/admin/users/{existing['id']}", key, {"password": password})
        action = "ready"
    else:
        code, _ = request("POST", f"{base}/auth/v1/admin/users", key, {
            "email": EMAIL, "password": password, "email_confirm": True,
            "user_metadata": {"display_name": "Learner"},
        })
        action = "created"
    if code not in (200, 201):
        print(f"Could not set up the local learner (HTTP {code}).", file=sys.stderr)
        return 1
    print(f"  local learner {action}: open http://localhost:3000 and start practising (no login needed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
