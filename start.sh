#!/usr/bin/env bash
# DeoShop one-command startup, PocketPro style.
#
# Usage: ./start.sh [--native] [--docker] [--build] [--rebuild] [--no-build] [--test] [--down]
#   (default)  Docker Compose stack when Docker works, otherwise the local
#              venv/Vite processes (native). Same ports, same health and
#              pairing checks either way; data in data/ is never wiped.
#   --native   run the local venv/Vite processes instead of Docker
#   --docker   force Docker (errors if Docker is not running)
#   --build    recreate the venv from scratch + clean frontend install
#              and build, then start
#   --rebuild  reinstall backend deps + frontend install and build
#              (cached), then start
#   --no-build start without building (errors if the venv or frontend
#              deps are missing)
#   --test     monitored startup: wait for both health endpoints and
#              report PASS/FAIL (the stack keeps running either way)
#   --down     stop the stack (data is kept)
#
# Run from the deoshop folder in Git Bash.
# Backend :5009, frontend :3009 (Vite dev, proxies /api). If a port is held
# by another app, it bumps to 5010..5019 / 3010..3019 and the stack still
# starts; a stale DeoShop server is stopped instead and the port is kept.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
SESSION_FILE="/tmp/deoshop-session.env"

valid_port() {
    case "$1" in
        ''|*[!0-9]*) return 1 ;;
    esac
    [ "$1" -ge 1 ] && [ "$1" -le 65535 ]
}

# User port selection: DEOSHOP_BE_PORT / DEOSHOP_FE_PORT exported by the
# user are the resolution base (defaults 5009/3009). A foreign holder still
# bumps +1 from there; a stale own server is still stopped and the port kept.
BASE_BE_PORT="${DEOSHOP_BE_PORT:-5009}"
BASE_FE_PORT="${DEOSHOP_FE_PORT:-3009}"
valid_port "${BASE_BE_PORT}" || { echo "ERROR: DEOSHOP_BE_PORT='${BASE_BE_PORT}' is not a valid port (1-65535)." >&2; exit 1; }
valid_port "${BASE_FE_PORT}" || { echo "ERROR: DEOSHOP_FE_PORT='${BASE_FE_PORT}' is not a valid port (1-65535)." >&2; exit 1; }

BUILD=false; REBUILD=false; NO_BUILD=false; TEST_REQUESTED=false; DOWN=false
DOCKER_MODE="auto"

while [ "${#}" -gt 0 ]; do
    case "$1" in
        --build) BUILD=true; shift ;;
        --rebuild) REBUILD=true; shift ;;
        --no-build) NO_BUILD=true; shift ;;
        --test) TEST_REQUESTED=true; shift ;;
        --down) DOWN=true; shift ;;
        --docker) DOCKER_MODE="docker"; shift ;;
        --native) DOCKER_MODE="native"; shift ;;
        -h|--help)
            echo "Usage: $0 [--native] [--docker] [--build] [--rebuild] [--no-build] [--test] [--down]"
            echo "  (default)  Docker stack when Docker works, else native venv/Vite"
            echo "  --native   run the local venv/Vite processes instead of Docker"
            echo "  --docker   force Docker (errors if Docker is not running)"
            echo "  --build    rebuild from scratch, then start"
            echo "  --rebuild  rebuild (cached), then start"
            echo "  --no-build start without building (errors if deps are missing)"
            echo "  --test     monitored startup: wait for both health endpoints, report PASS/FAIL"
            echo "  --down     stop the stack (data is kept)"
            exit 0
            ;;
        *) echo "Unknown arg: $1" >&2; exit 2 ;;
    esac
done

if [ "${DOWN}" = true ]; then
    echo "Stopping DeoShop (data is kept)..."
    bash "${SCRIPT_DIR}/stop-dev.sh"
    exit 0
fi

# --- Python helpers ---
find_venv_python() {
    if [ -x .venv/Scripts/python.exe ]; then echo ".venv/Scripts/python.exe";
    elif [ -x .venv/Scripts/python ]; then echo ".venv/Scripts/python";
    elif [ -x .venv/bin/python ]; then echo ".venv/bin/python";
    else echo ""; fi
}
find_venv_pip() {
    if [ -x .venv/Scripts/pip.exe ]; then echo ".venv/Scripts/pip.exe";
    elif [ -x .venv/Scripts/pip ]; then echo ".venv/Scripts/pip";
    elif [ -x .venv/bin/pip ]; then echo ".venv/bin/pip";
    else echo ""; fi
}
venv_missing() { [ -z "$(find_venv_python)" ]; }
frontend_missing() { [ ! -x frontend/node_modules/.bin/vite ]; }

PY_CMD=()
find_python() {
    local cand
    for cand in python3.12 python3 python; do
        if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys" >/dev/null 2>&1; then
            PY_CMD=("$cand"); return 0
        fi
    done
    if command -v py >/dev/null 2>&1 && py -3 -c "import sys" >/dev/null 2>&1; then
        PY_CMD=(py -3); return 0
    fi
    return 1
}

port_free() {
    # Bind 0.0.0.0, not 127.0.0.1: a holder on any interface (a Docker
    # 0.0.0.0 host mapping, a LAN IP) holds the port for us too, and a
    # 127.0.0.1-only test misses it. Set SO_REUSEADDR like a real server:
    # without it, a TIME_WAIT remnant from a stopped server's health
    # checks reads as "held" for up to a minute after the port is free.
    python3 - "$1" <<'PYEOF' 2>/dev/null
import socket, sys
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    s.bind(("0.0.0.0", int(sys.argv[1])))
    sys.exit(0)
except OSError:
    sys.exit(1)
finally:
    s.close()
PYEOF
}

# Resolve one host port: keep the base port when free, otherwise bump +1
# up to 10 times. Never stops another app's process to free a port.
resolve_port() {
    local p=$1 tries=0
    while [ $tries -lt 10 ]; do
        if port_free "$p"; then echo "$p"; return 0; fi
        p=$((p + 1)); tries=$((tries + 1))
    done
    return 1
}

# Best-effort holder name for a port: capture the listing first, then match
# lines in the captured text (never pipe a live listing into a matcher that
# can exit early under pipefail). Never fatal — returns 1 when unidentified.
port_holder() {
    local port="$1" listing="" line=""
    if command -v ss >/dev/null 2>&1; then listing="$(ss -ltnp 2>/dev/null || true)"; fi
    if [ -z "$listing" ] && command -v lsof >/dev/null 2>&1; then listing="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"; fi
    if [ -z "$listing" ] && command -v netstat >/dev/null 2>&1; then listing="$(netstat -ano 2>/dev/null || true)"; fi
    [ -n "$listing" ] || return 1
    while IFS= read -r line; do
        if [[ "$line" =~ :${port}([^0-9]|$) ]]; then
            printf '%s\n' "$line" | cut -c1-160
            return 0
        fi
    done <<< "$listing"
    return 1
}

# Report which case happened for one port (status to stderr; only the
# resolved port value ever goes to stdout, via resolve_port above).
report_port() {
    local label="$1" base="$2" resolved="$3" held_before="$4" holder=""
    if [ "$resolved" != "$base" ]; then
        holder="$(port_holder "$base" 2>/dev/null || true)"
        if [ -n "$holder" ]; then
            echo "$label port $base held by another app ($holder) — using $resolved." >&2
        else
            echo "$label port $base held by another app — using $resolved." >&2
        fi
    elif [ "$held_before" = true ]; then
        echo "$label port $base kept (stale DeoShop server stopped)." >&2
    else
        echo "$label port $base free — kept." >&2
    fi
}

docker_works() {
    command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1 && docker info >/dev/null 2>&1
}

# --- Decide mode ---
if [ "${DOCKER_MODE}" = "docker" ]; then
    docker_works || { echo "ERROR: Docker is not available/running. Run ./start.sh --native instead." >&2; exit 1; }
    DOCKER_MODE="docker"
elif [ "${DOCKER_MODE}" = "auto" ]; then
    if docker_works; then DOCKER_MODE="docker"; else DOCKER_MODE="native"; echo "Docker not available here — starting native (venv/Vite)."; fi
fi

# --- Build steps (native only; Docker images carry their own deps) ---
run_build() {
    local from_scratch="$1"
    if [ "${from_scratch}" = true ] || venv_missing; then
        find_python || { echo "ERROR: No working Python 3 found." >&2; exit 1; }
        if [ "${from_scratch}" = true ]; then echo "Building from scratch: recreating the venv..."; rm -rf .venv;
        else echo "Creating the venv..."; fi
        "${PY_CMD[@]}" -m venv .venv
    fi
    local pip; pip="$(find_venv_pip)"
    [ -n "${pip}" ] || { echo "ERROR: No venv pip found." >&2; exit 1; }
    echo "Installing backend deps..."
    "${pip}" install -r backend/requirements.txt
    command -v npm >/dev/null 2>&1 || { echo "ERROR: 'npm' not found. Install Node.js, then run ./start.sh --build again." >&2; exit 1; }
    if [ "${from_scratch}" = true ]; then
        echo "Installing frontend deps (clean, from the lockfile)..."
        bash "${SCRIPT_DIR}/stop-dev.sh" >/dev/null 2>&1 || true
        rm -rf frontend/node_modules
        (cd frontend && npm ci)
    else
        echo "Installing frontend deps..."
        (cd frontend && npm install)
    fi
    echo "Building the frontend..."
    (cd frontend && npm run build)
}

if [ "${DOCKER_MODE}" = "native" ]; then
    if [ "${BUILD}" = true ]; then run_build true;
    elif [ "${REBUILD}" = true ]; then run_build false;
    elif [ "${NO_BUILD}" = false ] && { venv_missing || frontend_missing; }; then
        echo "First run (or missing deps) — building once. Use --no-build to skip this."
        run_build false
    fi
    VENV_PY="$(find_venv_python)"
    [ -n "${VENV_PY}" ] || { echo "ERROR: No venv python found. Run ./start.sh --build to create it." >&2; exit 1; }
    frontend_missing && { echo "ERROR: Vite not found (frontend/node_modules/.bin/vite). Run ./start.sh --build." >&2; exit 1; }
fi

# --- Docker images build BEFORE port resolution, so a holder that appears
# during the build cannot make the check stale: resolve is immediately
# before starting. ---
if [ "${DOCKER_MODE}" = "docker" ]; then
    if [ "${BUILD}" = true ]; then echo "Building the Docker images from scratch..."; docker compose build --no-cache;
    elif [ "${REBUILD}" = true ]; then echo "Building the Docker images..."; docker compose build; fi
fi

# --- Stop stale DeoShop servers, then resolve ports ---
# Probe the requested base ports BEFORE stopping, so the report can tell a
# stopped own server apart from a foreign holder.
BE_HELD_BEFORE=false; FE_HELD_BEFORE=false
port_free "${BASE_BE_PORT}" || BE_HELD_BEFORE=true
port_free "${BASE_FE_PORT}" || FE_HELD_BEFORE=true
echo "Stopping any stale DeoShop servers..."
bash "${SCRIPT_DIR}/stop-dev.sh" >/dev/null 2>&1 || true
# Stopped own servers need a moment to release their ports; wait up to 5s
# for the base ports that were held before stopping, so a restart keeps
# its ports instead of bumping on a half-closed server.
tries=0
while [ $tries -lt 10 ]; do
    be_ok=true; fe_ok=true
    [ "${BE_HELD_BEFORE}" = true ] && { port_free "${BASE_BE_PORT}" || be_ok=false; }
    [ "${FE_HELD_BEFORE}" = true ] && { port_free "${BASE_FE_PORT}" || fe_ok=false; }
    if [ "$be_ok" = true ] && [ "$fe_ok" = true ]; then break; fi
    sleep 0.5; tries=$((tries + 1))
done

BE_PORT="$(resolve_port "${BASE_BE_PORT}")" || { echo "ERROR: no free backend port from ${BASE_BE_PORT} (+10)." >&2; exit 1; }
FE_PORT="$(resolve_port "${BASE_FE_PORT}")" || { echo "ERROR: no free frontend port from ${BASE_FE_PORT} (+10)." >&2; exit 1; }
export DEOSHOP_BE_PORT="${BE_PORT}" DEOSHOP_FE_PORT="${FE_PORT}"
report_port "Backend" "${BASE_BE_PORT}" "${BE_PORT}" "${BE_HELD_BEFORE}"
report_port "Frontend" "${BASE_FE_PORT}" "${FE_PORT}" "${FE_HELD_BEFORE}"

if [ "${DOCKER_MODE}" = "docker" ]; then
    {
        echo "DEOSHOP_MODE=docker"
        echo "DEOSHOP_BE_PORT=${BE_PORT}"
        echo "DEOSHOP_FE_PORT=${FE_PORT}"
    } > "${SESSION_FILE}"
    echo "Starting the DeoShop Docker stack..."
    if [ "${NO_BUILD}" = true ]; then docker compose up -d --no-build; else docker compose up -d; fi
else
    "${VENV_PY}" -m uvicorn backend.main:app --host 127.0.0.1 --port "${BE_PORT}" > /tmp/deoshop-be.log 2>&1 &
    BE_PID=$!
    echo "${BE_PID}" > /tmp/deoshop-be.pid
    (cd frontend && DEOSHOP_BE_PORT="${BE_PORT}" DEOSHOP_FE_PORT="${FE_PORT}" exec ./node_modules/.bin/vite) > /tmp/deoshop-fe.log 2>&1 &
    FE_PID=$!
    echo "${FE_PID}" > /tmp/deoshop-fe.pid
    {
        echo "DEOSHOP_MODE=native"
        echo "DEOSHOP_BE_PORT=${BE_PORT}"
        echo "DEOSHOP_FE_PORT=${FE_PORT}"
        echo "DEOSHOP_BE_PID=${BE_PID}"
        echo "DEOSHOP_FE_PID=${FE_PID}"
    } > "${SESSION_FILE}"
fi

# --- Wait for both servers ---
wait_for() {
    local url="$1" timeout="$2" tries=0
    while [ "$tries" -lt "$timeout" ]; do
        if curl -s -f "$url" >/dev/null 2>&1; then return 0; fi
        sleep 1; tries=$((tries + 1))
    done
    return 1
}
fail_startup() {
    if [ "${TEST_REQUESTED}" = true ]; then echo "STARTUP TEST FAILED" >&2;
    else echo "DeoShop failed to come up; stopping what was started." >&2; fi
    if [ "${DOCKER_MODE}" = "docker" ]; then
        docker compose logs --tail 20 >&2 || true
        docker compose down >/dev/null 2>&1 || true
        rm -f "${SESSION_FILE}"
    else
        echo "--- backend log (tail) ---" >&2; tail -20 /tmp/deoshop-be.log >&2 || true
        echo "--- frontend log (tail) ---" >&2; tail -20 /tmp/deoshop-fe.log >&2 || true
        kill "$(cat /tmp/deoshop-be.pid)" 2>/dev/null || true
        kill "$(cat /tmp/deoshop-fe.pid)" 2>/dev/null || true
    fi
    exit 1
}

if [ "${TEST_REQUESTED}" = true ]; then BE_TIMEOUT=60; FE_TIMEOUT=30; else BE_TIMEOUT=30; FE_TIMEOUT=15; fi

if command -v curl >/dev/null 2>&1; then
    if ! wait_for "http://127.0.0.1:${BE_PORT}/api/health" "${BE_TIMEOUT}" || ! wait_for "http://127.0.0.1:${FE_PORT}/" "${FE_TIMEOUT}"; then
        fail_startup
    fi
    # Pairing check: health THROUGH the frontend proxy must name DeoShop.
    # Another program can answer on a port and pass the plain waits while
    # every /api call 404s against it — require the app identity.
    paired=""
    for _try in 1 2 3 4 5 6 7 8 9 10; do
        if curl -s "http://127.0.0.1:${FE_PORT}/api/health" | grep -Eq '"app": ?"DeoShop"'; then paired=1; break; fi
        sleep 1
    done
    if [ -z "${paired}" ]; then
        echo "ERROR: the frontend is not connected to the DeoShop backend —" >&2
        echo "/api/health through the frontend (port ${FE_PORT}) did not come from DeoShop." >&2
        fail_startup
    fi
fi

print_success() {
    echo ""
    echo "================================================="
    echo "DeoShop Started Successfully"
    echo "================================================="
    echo ""
    echo "  Backend:  http://127.0.0.1:${BE_PORT}/api/health"
    echo "  Frontend: http://127.0.0.1:${FE_PORT}"
    echo ""
    echo "To view logs, run:"
    if [ "${DOCKER_MODE}" = "docker" ]; then echo "  docker compose logs -f";
    else echo "  tail -f /tmp/deoshop-be.log /tmp/deoshop-fe.log"; fi
    echo "To stop (data is kept), run:"
    echo "  ./start.sh --down"
}

if [ "${TEST_REQUESTED}" = true ]; then
    echo ""
    echo "STARTUP TEST PASSED — backend and frontend are up"
    print_success
    exit 0
fi
print_success
