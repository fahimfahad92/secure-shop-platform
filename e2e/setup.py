"""Checks a computer for what the stack needs, and creates the development secrets file."""

import os
import re
import secrets
import shutil
import subprocess
import sys

import stack

ENV_FILE = stack.ROOT / "docker" / ".env"
ENV_EXAMPLE = stack.ROOT / "docker" / ".env.example"


def run():
    """Prints one line per check. Returns 0 when everything is ready, 2 otherwise."""
    results = [_python(), _java(), _docker(), _compose(), _keycloak_name(), _ports(), _dev_secrets()]
    for ok, text in results:
        print(("  ok       " if ok else "  MISSING  ") + text)
    if all(ok for ok, _ in results):
        print("\nReady. Next: run the full-stack check (see e2e/README.md)")
        return 0
    print("\nFix the lines marked MISSING, then run setup again.")
    return 2


def _python():
    version = ".".join(map(str, sys.version_info[:3]))
    return sys.version_info >= (3, 9), f"Python {version} (needs 3.9 or later)"


def _java():
    output = _output([stack.java(), "-version"])
    found = re.search(r'version "(\d+)', output or "")
    if found is None:
        return False, "JDK 21: java was not found. Install it, or set JAVA_HOME to it"
    return int(found.group(1)) >= 21, f"Java {found.group(1)} at '{stack.java()}' (needs 21 or later)"


def _docker():
    if shutil.which("docker") is None:
        return False, "Docker: not installed. Install Docker Desktop"
    return _output(["docker", "info"]) is not None, "Docker is running (if missing: start Docker Desktop)"


def _compose():
    version = (_output(["docker", "compose", "version", "--short"]) or "").strip().lstrip("v")
    found = re.match(r"(\d+)\.(\d+)", version)
    ok = found is not None and (int(found.group(1)), int(found.group(2))) >= (2, 24)
    return ok, f"Docker Compose {version or 'not found'} (needs 2.24 or later)"


def _keycloak_name():
    if stack.keycloak_name_resolves():
        return True, f"{stack.KEYCLOAK_HOST} leads to this computer"
    return False, stack.KEYCLOAK_NAME_HELP


def _ports():
    if stack.STATE_FILE.exists():
        return True, "Ports: the full-stack check is already up and uses them"
    busy = stack.busy_ports()
    return not busy, "Ports free" if not busy else "Ports in use: " + ", ".join(busy) + ". Stop what uses them"


def _dev_secrets():
    """docker/.env is for the development stack. It is created once and never changed here."""
    if ENV_FILE.exists():
        values = dict(line.split("=", 1) for line in _lines(ENV_FILE) if "=" in line and not line.startswith("#"))
        empty = [name for name in stack.SECRET_NAMES if not values.get(name, "").strip()]
        if empty:
            return False, "docker/.env has no value for: " + ", ".join(empty)
        return True, "docker/.env exists, left unchanged"
    if (stack.ROOT / "docker" / "keycloak-data").exists():
        # Keycloak took its secrets from the old file at its first start. New ones would not match.
        return False, (
            "docker/.env is gone, but docker/keycloak-data/ still has a realm with the old secrets."
            " Restore the old file, or ask the owner before deleting that folder to start fresh"
        )
    lines = []
    for line in _lines(ENV_EXAMPLE):
        name = line.split("=", 1)[0]
        lines.append(f"{name}={secrets.token_hex(32)}" if name in stack.SECRET_NAMES else line)
    missing = [name for name in stack.SECRET_NAMES if not any(line.startswith(name + "=") for line in lines)]
    if missing:
        return False, "docker/.env.example does not list: " + ", ".join(missing)
    # Always \n: the file is also read by bash, where a \r would become part of the secret.
    descriptor = os.open(ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with open(descriptor, "w", encoding="utf-8", newline="\n") as file:
        file.write("\n".join(lines) + "\n")
    return True, "docker/.env created with three new random secrets (git-ignored, for this computer only)"


def _lines(path):
    return path.read_text(encoding="utf-8").splitlines()


def _output(command):
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None
