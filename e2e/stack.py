"""Starts and stops the whole stack for the full-stack check: Postgres, Keycloak, four services."""

import json
import os
import secrets
import shutil
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN_DIR = ROOT / "e2e" / ".run"
STATE_FILE = RUN_DIR / "state.json"
WINDOWS = os.name == "nt"

# One name for browser, services and containers (ADR-0017). It is part of every token.
KEYCLOAK_HOST = "keycloak.localhost"
KEYCLOAK = f"http://{KEYCLOAK_HOST}:9090"
REALM = KEYCLOAK + "/realms/secure-shop"
GATEWAY = "http://localhost:8080"
ORDER = "http://localhost:8081"
PRODUCT = "http://localhost:8082"
USER = "http://localhost:8083"

# Service name -> (URL that answers once it is up, the status it answers with).
SERVICES = {
    "product-service": (PRODUCT + "/products", 200),
    "order-service": (ORDER + "/orders", 401),
    "user-service": (USER + "/users/me", 401),
    "gateway": (GATEWAY + "/", 200),
}
PORTS = {5432: "Postgres", 8080: "Gateway", 8081: "Order", 8082: "Product", 8083: "User", 9090: "Keycloak"}
KEYCLOAK_NAME_HELP = (
    f"{KEYCLOAK_HOST} does not lead to this computer. Add this line to the hosts file"
    f" (/etc/hosts, on Windows C:\\Windows\\System32\\drivers\\etc\\hosts): 127.0.0.1 {KEYCLOAK_HOST}"
)
SECRET_NAMES = (
    "KEYCLOAK_GATEWAY_CLIENT_SECRET",
    "KEYCLOAK_TEST_CLIENT_SECRET",
    "KEYCLOAK_ADMIN_CLIENT_SECRET",
)


class StackError(Exception):
    """The stack could not be started or used; the message says what to do."""


def log_file(service):
    return RUN_DIR / (service + ".log")


def load_state():
    if not STATE_FILE.exists():
        raise StackError("The stack is not running. Start it with: python3 e2e/run.py up")
    return json.loads(STATE_FILE.read_text())


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))
    if not WINDOWS:
        STATE_FILE.chmod(0o600)


def up():
    if STATE_FILE.exists():
        raise StackError("A run is already up (or was not cleaned up). Stop it with: python3 e2e/run.py down")
    if shutil.which("docker") is None or _quiet(["docker", "info"]) != 0:
        raise StackError("Docker is not running. Start Docker Desktop and try again.")
    if not keycloak_name_resolves():
        raise StackError(KEYCLOAK_NAME_HELP)
    busy = busy_ports()
    if busy:
        raise StackError("Ports already in use: " + ", ".join(busy) + ". Stop the development stack first.")

    RUN_DIR.mkdir(exist_ok=True)
    for old in RUN_DIR.glob("*.log"):
        old.unlink()
    state = {"secrets": {name: secrets.token_hex(32) for name in SECRET_NAMES}, "pids": {}}
    save_state(state)

    print("Starting Postgres and Keycloak, building the four services ...", flush=True)
    with ThreadPoolExecutor() as pool:
        containers = pool.submit(_start_containers, state)
        for build in [pool.submit(_build, name) for name in SERVICES]:
            build.result()
        containers.result()

    print("Starting the services ...", flush=True)
    for name in SERVICES:
        _spawn(state, name)
    for name in SERVICES:
        _wait_for_service(state, name)
    print("Stack is up. Gateway: " + GATEWAY, flush=True)


def down():
    if not STATE_FILE.exists():
        print("Nothing to stop.")
        return
    state = load_state()
    for name in list(state["pids"]):
        stop_service(state, name)
    result = _compose(state, "down", "--volumes", "--timeout", "5")
    if result.returncode != 0:
        raise StackError("docker compose down failed:\n" + result.stdout)
    STATE_FILE.unlink()
    print("Stack stopped, its data is gone. Logs stay in e2e/.run/", flush=True)


def busy_ports():
    return [f"{port} ({name})" for port, name in PORTS.items() if _port_open(port)]


def keycloak_name_resolves():
    """Names under .localhost should mean this computer, but not every system does that."""
    try:
        found = socket.getaddrinfo(KEYCLOAK_HOST, 9090, type=socket.SOCK_STREAM)
    except OSError:
        return False
    return all(address[4][0] in ("127.0.0.1", "::1") for address in found)


def java():
    home = os.environ.get("JAVA_HOME")
    return str(Path(home) / "bin" / "java") if home else "java"


def start_service(state, name):
    _spawn(state, name)
    _wait_for_service(state, name)


def stop_service(state, name):
    pid = state["pids"].pop(name, None)
    if pid is not None and _is_ours(pid, name):
        if WINDOWS:
            _quiet(["taskkill", "/PID", str(pid), "/T", "/F"])
        else:
            os.kill(pid, signal.SIGTERM)
            deadline = time.time() + 15
            while _is_ours(pid, name) and time.time() < deadline:
                _reap(pid)
                time.sleep(0.1)
            if _is_ours(pid, name):
                os.kill(pid, signal.SIGKILL)
    save_state(state)


def _start_containers(state):
    result = _compose(state, "up", "--detach")
    if result.returncode != 0:
        raise StackError("docker compose up failed:\n" + result.stdout)
    _wait_for(REALM + "/.well-known/openid-configuration", 200, 120, "Keycloak", "docker logs secure-shop-e2e-keycloak")


def _compose(state, *args):
    command = [
        "docker", "compose", "--project-name", "secure-shop-e2e",
        "--file", str(ROOT / "docker" / "docker-compose.yml"),
        "--file", str(ROOT / "e2e" / "docker-compose.e2e.yml"),
    ]
    return subprocess.run(
        command + list(args),
        env={**os.environ, **state["secrets"]},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def _build(name):
    folder = ROOT / "backend" / name
    wrapper = str(folder / ("mvnw.cmd" if WINDOWS else "mvnw"))
    # "clean" so that a jar left over from another version can't be the one that runs.
    result = subprocess.run(
        [wrapper, "-B", "-ntp", "-q", "-DskipTests", "clean", "package"],
        cwd=folder,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if result.returncode != 0:
        raise StackError(f"Building {name} failed:\n{result.stdout[-3000:]}")


def _jar(name):
    jars = list((ROOT / "backend" / name / "target").glob(name + "-*.jar"))
    if len(jars) != 1:
        raise StackError(f"Expected one jar for {name}, found {len(jars)}")
    return jars[0]


def _spawn(state, name):
    command = [java(), "-jar", str(_jar(name))]
    if name == "gateway":
        command.append("--spring.profiles.active=dev")
    with open(log_file(name), "ab") as log:
        process = subprocess.Popen(
            command,
            cwd=ROOT / "backend" / name,
            env={**os.environ, **state["secrets"]},
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            # Its own group either way, so Ctrl+C in the terminal doesn't stop it halfway.
            start_new_session=not WINDOWS,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if WINDOWS else 0,
        )
    state["pids"][name] = process.pid
    save_state(state)


def _wait_for_service(state, name):
    url, status = SERVICES[name]
    pid = state["pids"][name]

    def alive():
        _reap(pid)
        return _is_ours(pid, name)

    _wait_for(url, status, 60, name, str(log_file(name)), alive)


def _wait_for(url, status, seconds, name, where, alive=lambda: True):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if not alive():
            raise StackError(f"{name} stopped while starting. See {where}")
        if _status_of(url) == status:
            return
        time.sleep(0.3)
    raise StackError(f"{name} did not answer {status} on {url} within {seconds} s. See {where}")


def _status_of(url):
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except OSError:
        return None


def _port_open(port):
    with socket.socket() as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def _is_ours(pid, name):
    """True only for our own java process, in case the id was reused after a crash or reboot."""
    if WINDOWS:
        listing = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], stdout=subprocess.PIPE, text=True)
        return "java" in listing.stdout.lower()
    listing = subprocess.run(["ps", "-ww", "-o", "command=", "-p", str(pid)], stdout=subprocess.PIPE, text=True)
    return f"{name}-" in listing.stdout and ".jar" in listing.stdout


def _reap(pid):
    """Collects a finished child, which would otherwise stay listed as a zombie."""
    if not WINDOWS:
        try:
            os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            pass  # started by an earlier command, not our child


def _quiet(command):
    return subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
