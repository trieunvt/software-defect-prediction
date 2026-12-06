#!/usr/bin/env bash
# Local launcher; compatible with Ubuntu Bash and macOS's bundled Bash 3.2.
set -euo pipefail

usage() {
    cat <<'HELP'
Usage: ./start.sh [options]

Start ModuleScope from any working directory. Creates a virtual environment,
installs missing dependencies, initializes the workspace, then runs one server.

Options:
  --demo           Create demonstration accounts on an empty workspace.
  --host ADDRESS   Bind address (default: 127.0.0.1).
  --port NUMBER    Port (default: 8000).
  --python PATH    Python interpreter (supported: 3.10–3.13).
  --venv PATH      Virtual environment (default: .venv beside this script).
  --install        Run pip installation even if dependencies already satisfy requirements.
  --reload         Enable development reload; reloading ends existing sessions.
  -h, --help       Show this help.

Examples:
  ./start.sh
  ./start.sh --demo --port 8001
  ./start.sh --python python3.12 --venv .venv-local

First run without --demo asks for administrator credentials in your terminal.
Existing accounts, predictions and trained models are preserved.
Set SDP_RUNTIME_DIR and SDP_MODEL_DIR to use a separate workspace.
Stop the foreground server with Ctrl+C.
HELP
}

die() { printf '\n[Error] %s\n' "$*" >&2; exit 1; }
info() { printf '[ModuleScope] %s\n' "$*"; }
need_value() {
    if [ "$#" -lt 2 ] || [ -z "$2" ]; then
        die "$1 requires a value. Run ./start.sh --help."
    fi
}

host="127.0.0.1"
port="8000"
selected_python=""
venv_dir=""
demo=false
reload=false
force_install=false
launch_dir="$(pwd -P)"
while [ "$#" -gt 0 ]; do
    case "$1" in
        --demo) demo=true; shift ;;
        --host) need_value "$@"; host="$2"; shift 2 ;;
        --port) need_value "$@"; port="$2"; shift 2 ;;
        --python) need_value "$@"; selected_python="$2"; shift 2 ;;
        --venv) need_value "$@"; venv_dir="$2"; shift 2 ;;
        --install) force_install=true; shift ;;
        --reload) reload=true; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unknown option: $1. Run ./start.sh --help." ;;
    esac
done

case "$(uname -s)" in
    Linux) os_name="Ubuntu / Linux" ;;
    Darwin) os_name="macOS" ;;
    *) die "Supported operating systems are Ubuntu/Linux and macOS." ;;
esac

case "$selected_python" in
    /*|"") ;;
    */*) selected_python="$launch_dir/$selected_python" ;;
esac

script_dir="$(cd -P -- "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$script_dir"
[ -f "$script_dir/app/main.py" ] || die "Place start.sh in the project directory beside app/."
[ -f "$script_dir/requirements.txt" ] || die "Missing requirements.txt."
[ -f "$script_dir/data/downloads/jm1.csv" ] || die "Missing data/downloads/jm1.csv. Extract the JM1 dataset first."

supported_python() {
    "$1" -c 'import sys; raise SystemExit(0 if (3, 10) <= sys.version_info[:2] <= (3, 13) else 1)' 2>/dev/null
}
if [ -n "$selected_python" ]; then
    command -v "$selected_python" >/dev/null 2>&1 || die "Python executable not found: $selected_python"
    supported_python "$selected_python" || die "Use Python 3.10–3.13 with this project's scikit-learn version."
else
    for candidate in python3 python3.12 python3.11 python3.13 python3.10; do
        if command -v "$candidate" >/dev/null 2>&1 && supported_python "$candidate"; then
            selected_python="$candidate"
            break
        fi
    done
    if [ -z "$selected_python" ]; then
        if [ "$os_name" = "macOS" ]; then
            die "Install Python 3.12 (for example: brew install python@3.12), then use --python python3.12."
        fi
        die "Install Python 3.10–3.13 and its venv package (for example: sudo apt install python3 python3-venv)."
    fi
fi
# Resolve before changing directories again, including relative interpreter paths.
selected_python="$("$selected_python" -c 'import sys; print(sys.executable)')"
info "$os_name · $("$selected_python" --version 2>&1)"

# Use Python for portable address/port checks instead of platform-specific lsof/netstat.
if ! "$selected_python" - "$host" "$port" <<'PY'
import socket
import sys

host, raw_port = sys.argv[1:]
if not raw_port.isascii() or not raw_port.isdecimal() or not 1 <= int(raw_port) <= 65535:
    print("[Error] Port must be an integer from 1 to 65535.", file=sys.stderr)
    raise SystemExit(1)
try:
    addresses = socket.getaddrinfo(host, int(raw_port), type=socket.SOCK_STREAM)
    # Check every bind address; e.g. localhost can resolve to both IPv4 and IPv6.
    for family, kind, protocol, _, address in addresses:
        with socket.socket(family, kind, protocol) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind(address)
except OSError as error:
    print(f"[Error] Cannot bind {host}:{raw_port}: {error}. Choose another --host or --port.", file=sys.stderr)
    raise SystemExit(1)
PY
then
    exit 1
fi

venv_dir="${venv_dir:-$script_dir/.venv}"
case "$venv_dir" in /*) ;; *) venv_dir="$script_dir/$venv_dir" ;; esac
if [ ! -e "$venv_dir" ]; then
    info "Creating virtual environment: $venv_dir"
    if ! "$selected_python" -m venv "$venv_dir"; then
        die "Virtual environment creation failed. On Ubuntu install the matching python3-venv package; on macOS use a Homebrew/python.org Python. Retry with --venv pointing to a new directory."
    fi
fi
[ -f "$venv_dir/pyvenv.cfg" ] || die "$venv_dir is not a Python virtual environment. Choose a different --venv directory."
venv_python="$venv_dir/bin/python"
[ -x "$venv_python" ] || die "The virtual environment is broken or from another machine. Choose a new --venv directory."
supported_python "$venv_python" || die "The existing virtual environment must use Python 3.10–3.13. Choose another --venv directory."
"$venv_python" -m pip --version >/dev/null 2>&1 || die "The virtual environment has no pip. Create a new environment with a Python installation that includes ensurepip."

dependencies_ready() {
    "$venv_python" - "$script_dir/requirements.txt" <<'PY'
import importlib
import importlib.metadata
import sys
from pathlib import Path
from pip._vendor.packaging.requirements import Requirement

try:
    for line in Path(sys.argv[1]).read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        requirement = Requirement(line)
        if requirement.marker and not requirement.marker.evaluate():
            continue
        version = importlib.metadata.version(requirement.name)
        if not requirement.specifier.contains(version, prereleases=True):
            raise RuntimeError(f"{requirement.name} {version} does not satisfy {requirement.specifier}")
        # Include optional dependencies requested by e.g. uvicorn[standard].
        for dependency in importlib.metadata.requires(requirement.name) or []:
            child = Requirement(dependency)
            contexts = [{"extra": ""}] + [{"extra": extra} for extra in requirement.extras]
            if child.marker and not any(child.marker.evaluate(context) for context in contexts):
                continue
            installed = importlib.metadata.version(child.name)
            if not child.specifier.contains(installed, prereleases=True):
                raise RuntimeError(f"{child.name} {installed} does not satisfy {child.specifier}")
    for module in ("fastapi", "uvicorn", "numpy", "pandas", "sklearn", "multipart"):
        importlib.import_module(module)
except Exception as error:
    print(f"[ModuleScope] Dependencies need installation or repair: {error}")
    raise SystemExit(1)
PY
}

if [ "$force_install" = true ] || ! dependencies_ready; then
    info "Installing requirements into the virtual environment (internet may be required)."
    if ! "$venv_python" -m pip install --disable-pip-version-check -r "$script_dir/requirements.txt"; then
        die "Dependency installation failed. Check connectivity and the pip output above, then rerun this script."
    fi
    dependencies_ready || die "Dependency verification failed after installation. Choose a fresh --venv directory."
else
    info "Dependencies are already installed."
fi

if [ "$demo" = true ]; then
    info "Initializing demonstration accounts only if this workspace has no accounts."
    "$venv_python" -m app.manage init --demo
else
    if ! "$venv_python" -c 'from app import auth; raise SystemExit(0 if auth.accounts() else 1)'; then
        [ -t 0 ] || die "First setup needs an interactive terminal for administrator credentials. Run again in a terminal, or use --demo for local testing."
        info "First setup: enter your administrator email and password below."
    fi
    "$venv_python" -m app.manage init
fi

if ! "$venv_python" -c 'from app import auth, ml; assert auth.accounts(), "No accounts configured"; print("Active model:", ml.info()["version"])'; then
    die "Workspace validation failed. Inspect the error above. To intentionally retrain/activate a model, use this environment's Python: python -m app.manage train --activate."
fi

case "$host" in
    0.0.0.0) browser_host="127.0.0.1" ;;
    ::) browser_host="[::1]" ;;
    *:*) browser_host="[$host]" ;;
    *) browser_host="$host" ;;
esac
printf '\nOpen: http://%s:%s\nStop: Ctrl+C\n\n' "$browser_host" "$port"
server_args=(app.main:app --host "$host" --port "$port" --workers 1)
if [ "$reload" = true ]; then
    server_args+=(--reload)
fi
# Replace Bash so Ctrl+C/termination reaches Uvicorn directly.
exec "$venv_python" -m uvicorn "${server_args[@]}"
