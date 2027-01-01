"""Starts and stops the whole stack for the full-stack check: Postgres, Keycloak, four services."""

import json
import os
import re
import secrets
import shutil
import socket
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN_DIR = ROOT / "e2e" / ".run"
STATE_FILE = RUN_DIR / "state.json"
PROJECT = "secure-shop-e2e"
WINDOWS = os.name == "nt"

# One name for browser, services and containers (ADR-0017). It is part of every token.
KEYCLOAK_HOST = "keycloak.localhost"
KEYCLOAK = f"http://{KEYCLOAK_HOST}:9090"
REALM = KEYCLOAK + "/realms/secure-shop"
GATEWAY = "http://localhost:8080"
ORDER = "http://localhost:8081"
PRODUCT = "http://localhost:8082"
USER = "http://localhost:8083"

SERVICES = ("product-service", "order-service", "user-service", "gateway")
PORTS = {5432: "Postgres", 8080: "Gateway", 8081: "Order", 8082: "Product", 8083: "User", 9090: "Keycloak"}
# What people start, and the same with the internal ports open and dev login on.
DEFAULT, DEBUG = "default", "debug"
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


def load_state():
    if not STATE_FILE.exists():
        raise StackError("The stack is not running. Start it with: python3 e2e/run.py up")
    return json.loads(STATE_FILE.read_text())


def up():
    """Builds the images and starts the default stack."""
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
    state = {"secrets": {name: secrets.token_hex(32) for name in SECRET_NAMES}, "setup": DEFAULT}
    _save_state(state)

    print("Building the four images ...", flush=True)
    _must(_compose(state, "build", "--quiet"), "Building the images")
    print("Starting the stack ...", flush=True)
    _start(state)
    print("Stack is up. Gateway: " + GATEWAY, flush=True)


def use(setup):
    """Switches the running stack to DEFAULT or DEBUG. Data is kept; does nothing if it is there already."""
    state = load_state()
    if state["setup"] == setup:
        return
    print(f"\nSwitching to the {setup} setup ...", flush=True)
    _save_logs(state)  # the services get new containers, and their logs go with the old ones
    state["setup"] = setup
    _save_state(state)
    _start(state)


def down():
    if not STATE_FILE.exists():
        print("Nothing to stop.")
        return
    state = load_state()
    _save_logs(state)
    # By name only, so that it also works when a compose file is broken.
    _must(_run(["docker", "compose", "--project-name", PROJECT, "down", "--volumes", "--timeout", "5"]), "docker compose down")
    STATE_FILE.unlink()
    print("Stack stopped, its data is gone. Logs stay in e2e/.run/", flush=True)


def stop_service(name):
    _must(_compose(load_state(), "stop", "--timeout", "15", name), f"Stopping {name}")


def start_service(name):
    _must(_compose(load_state(), "up", "--detach", "--no-build", "--no-deps", "--wait", name), f"Starting {name}")


def log_of(name):
    """Everything a service logged in this run, including containers that were replaced since."""
    saved = _log_file(name)
    return (saved.read_text(encoding="utf-8") if saved.exists() else "") + _live_log(load_state(), name)


def published_ports():
    """(address, port) of every port this stack publishes, as Docker reports it."""
    ids = _must(_compose(load_state(), "ps", "--quiet"), "docker compose ps").split()
    bindings = _must(
        _run(["docker", "inspect", "--format", "{{json .NetworkSettings.Ports}}", *ids]), "docker inspect"
    )
    return {
        (host["HostIp"], int(host["HostPort"]))
        for line in bindings.splitlines()
        for hosts in json.loads(line).values()
        for host in hosts or []
    }


def address_of(name):
    """A container's own address on its network (the first one, if it has two)."""
    container = _must(_compose(load_state(), "ps", "--quiet", name), "docker compose ps").strip()
    found = _must(
        _run(["docker", "inspect", "--format", "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}", container]),
        "docker inspect",
    )
    return found.split()[0]


def can_connect(service, host, port):
    """Whether a container can open a TCP connection to host:port."""
    if not re.fullmatch(r"[\w.-]+", host):
        raise ValueError(host)
    probe = f"timeout 3 bash -c 'exec 3<>/dev/tcp/{host}/{int(port)}'"
    return _compose(load_state(), "exec", "-T", service, "bash", "-c", probe).returncode == 0


def network_address():
    """This computer's address on the local network, or None when it isn't on one."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # UDP: picks a route, sends nothing
            address = probe.getsockname()[0]
        except OSError:
            return None
    return None if address.startswith("127.") else address


def port_open(port, address="127.0.0.1"):
    with socket.socket() as probe:
        probe.settimeout(0.5)
        return probe.connect_ex((address, port)) == 0


def busy_ports():
    return [f"{port} ({name})" for port, name in PORTS.items() if port_open(port)]


def keycloak_name_resolves():
    """Names under .localhost should mean this computer, but not every system does that."""
    try:
        found = socket.getaddrinfo(KEYCLOAK_HOST, 9090, type=socket.SOCK_STREAM)
    except OSError:
        return False
    return all(address[4][0] in ("127.0.0.1", "::1") for address in found)


def _start(state):
    result = _compose(state, "up", "--detach", "--no-build", "--wait", "--wait-timeout", "180")
    if result.returncode != 0:
        _save_logs(state)
        raise StackError(f"The stack did not start. Logs: {RUN_DIR}\n{result.stdout[-3000:]}")


def _save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))
    if not WINDOWS:
        STATE_FILE.chmod(0o600)


def _save_logs(state):
    for name in (*SERVICES, "keycloak", "postgres"):
        with open(_log_file(name), "a", encoding="utf-8") as log:
            log.write(_live_log(state, name))


def _live_log(state, name):
    result = _compose(state, "logs", "--no-color", "--no-log-prefix", name)
    return result.stdout if result.returncode == 0 else ""


def _log_file(name):
    return RUN_DIR / (name + ".log")


def _compose(state, *args):
    files = [ROOT / "docker" / "docker-compose.yml"]
    if state["setup"] == DEBUG:
        files.append(ROOT / "docker" / "docker-compose.debug.yml")
    files.append(ROOT / "e2e" / "docker-compose.e2e.yml")
    command = ["docker", "compose", "--project-name", PROJECT]
    for file in files:
        command += ["--file", str(file)]
    return _run(command + list(args), {**os.environ, **state["secrets"]})


def _run(command, env=None):
    return subprocess.run(
        command,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _must(result, what):
    if result.returncode != 0:
        raise StackError(f"{what} failed:\n{result.stdout[-3000:]}")
    return result.stdout


def _quiet(command):
    return subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
