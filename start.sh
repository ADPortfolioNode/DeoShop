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
# by another app, it bumps +1 (up to +50) and the stack still starts; a
# stale DeoShop server is stopped instead and the port is kept. Another
# app is never stopped to free a port.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
SESSION_FILE="/tmp/deoshop-session.env"

# Bounded runner: run_bounded SECONDS command... (124 = timed out).
# Shell functions take the background path (timeout cannot run them).
run_bounded() {
    local limit="$1"; shift
    if [ "$(type -t "$1" 2>/dev/null)" != "function" ]; then
        if command -v timeout >/dev/null 2>&1; then timeout "$limit" "$@"; return $?; fi
        if command -v gtimeout >/dev/null 2>&1; then gtimeout "$limit" "$@"; return $?; fi
    fi
    "$@" & local pid=$! waited=0
    while kill -0 "$pid" 2>/dev/null; do
        if [ "$waited" -ge "$limit" ]; then
            kill "$pid" 2>/dev/null; sleep 2; kill -9 "$pid" 2>/dev/null
            wait "$pid" 2>/dev/null; return 124
        fi
        sleep 1; waited=$((waited + 1))
    done
    wait "$pid"; return $?
}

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
    if command -v py >/dev/null 2>&1 && run_bounded 5 py -3 -c "import sys" >/dev/null 2>&1; then
        PY_CMD=(py -3); return 0
    fi
    for cand in python python3.12 python3; do
        if command -v "$cand" >/dev/null 2>&1 && run_bounded 5 "$cand" -c "import sys" >/dev/null 2>&1; then
            PY_CMD=("$cand"); return 0
        fi
    done
    return 1
}

# Port probe: NEVER hardcode `python3`. On Windows Git Bash, `python3`
# is usually the Microsoft Store stub — it cannot run code, so every
# port read as "busy" and startup died with "no free backend port"
# even on a free machine (Deo, 2026-12-18). Use a Python proven to run
# (venv first, then find_python's import test), else a PowerShell
# TcpListener bind test on Windows. If no probe works, that is a plain
# "could not test ports" error — never reported as ports being busy.
PROBE_PY=()
PROBE_MODE=""
resolve_probe() {
    [ -n "${PROBE_MODE}" ] && return 0
    local venv_py; venv_py="$(find_venv_python)"
    if [ -n "${venv_py}" ] && run_bounded 5 "${venv_py}" -c "import sys" >/dev/null 2>&1; then
        PROBE_PY=("${venv_py}"); PROBE_MODE="python"; return 0
    fi
    if find_python; then PROBE_PY=("${PY_CMD[@]}"); PROBE_MODE="python"; return 0; fi
    if command -v powershell.exe >/dev/null 2>&1; then PROBE_MODE="powershell"; return 0; fi
    if command -v pwsh >/dev/null 2>&1; then PROBE_MODE="pwsh"; return 0; fi
    return 1
}

port_free() {
    # Bind BOTH 0.0.0.0 and 127.0.0.1: Compose publishes 0.0.0.0, and
    # on Windows a bind to only one can succeed while another app holds
    # the other — the port reads free here and Compose fails with the
    # frontend stopped. SO_REUSEADDR only off Windows: there it lets a
    # second bind succeed over a live holder (false "free"); on POSIX
    # it stops a TIME_WAIT remnant reading as held.
    resolve_probe || return 2
    if [ "${PROBE_MODE}" = "python" ]; then
        run_bounded 5 "${PROBE_PY[@]}" - "$1" <<'PYEOF' 2>/dev/null
import socket, sys
for host in ("0.0.0.0", "127.0.0.1"):
    s = socket.socket()
    if sys.platform != "win32":
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind((host, int(sys.argv[1])))
    except OSError:
        s.close(); sys.exit(1)
    s.close()
sys.exit(0)
PYEOF
        return $?
    fi
    local ps="powershell.exe"; [ "${PROBE_MODE}" = "pwsh" ] && ps="pwsh"
    run_bounded 10 "${ps}" -NoProfile -NonInteractive -Command \
        "try { foreach (\$a in @('0.0.0.0','127.0.0.1')) { \$l=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Parse(\$a),$1); \$l.Start(); \$l.Stop() }; exit 0 } catch { exit 1 }" \
        >/dev/null 2>&1
}

# Prove the probe itself works (bind an ephemeral port) before trusting
# a single "busy" answer from it.
probe_self_test() {
    resolve_probe || return 1
    port_free 0
}

# Resolve one host port: keep the base port when free, otherwise bump +1
# up to 50 times. Never stops another app's process to free a port.
PORT_WALK=50
resolve_port() {
    local p=$1 tries=0
    while [ $tries -lt ${PORT_WALK} ]; do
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
    if command -v ss >/dev/null 2>&1; then listing="$(run_bounded 5 ss -ltnp 2>/dev/null || true)"; fi
    if [ -z "$listing" ] && command -v lsof >/dev/null 2>&1; then listing="$(run_bounded 5 lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"; fi
    if [ -z "$listing" ] && command -v netstat >/dev/null 2>&1; then listing="$(run_bounded 5 netstat -ano 2>/dev/null || true)"; fi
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
    # Bounded: Docker Desktop stopped/still-starting must not hang here.
    command -v docker >/dev/null 2>&1 || return 1
    run_bounded 15 docker compose version >/dev/null 2>&1 && run_bounded 15 docker info >/dev/null 2>&1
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
        run_bounded 300 "${PY_CMD[@]}" -m venv .venv || { echo "ERROR: Could not create the venv." >&2; exit 1; }
    fi
    local pip; pip="$(find_venv_pip)"
    [ -n "${pip}" ] || { echo "ERROR: No venv pip found." >&2; exit 1; }
    echo "Installing backend deps..."
    run_bounded 900 "${pip}" install -r backend/requirements.txt || { echo "ERROR: Backend deps install failed or took too long." >&2; exit 1; }
    command -v npm >/dev/null 2>&1 || { echo "ERROR: 'npm' not found. Install Node.js, then run ./start.sh --build again." >&2; exit 1; }
    if [ "${from_scratch}" = true ]; then
        echo "Installing frontend deps (clean, from the lockfile)..."
        bash "${SCRIPT_DIR}/stop-dev.sh" >/dev/null 2>&1 || true
        rm -rf frontend/node_modules
        (cd frontend && run_bounded 900 npm ci) || { echo "ERROR: Frontend install failed or took too long." >&2; exit 1; }
    else
        echo "Installing frontend deps..."
        (cd frontend && run_bounded 900 npm install) || { echo "ERROR: Frontend install failed or took too long." >&2; exit 1; }
    fi
    echo "Building the frontend..."
    (cd frontend && run_bounded 900 npm run build) || { echo "ERROR: Frontend build failed or took too long." >&2; exit 1; }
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
    if [ "${BUILD}" = true ]; then echo "Building the Docker images from scratch (gives up after 30 minutes)...";
        run_bounded 1800 docker compose build --no-cache || { echo "ERROR: Docker build failed or took too long. Is Docker Desktop running? Or run ./start.sh --native." >&2; exit 1; }
    elif [ "${REBUILD}" = true ]; then echo "Building the Docker images (gives up after 15 minutes)...";
        run_bounded 900 docker compose build || { echo "ERROR: Docker build failed or took too long. Is Docker Desktop running? Or run ./start.sh --native." >&2; exit 1; }
    fi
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

if ! probe_self_test; then
    echo "ERROR: DeoShop could not test which ports are free on this machine." >&2
    echo "No working Python or PowerShell was found for the port check." >&2
    echo "Install Python 3 (python.org, tick 'Add to PATH'), then run ./start.sh --build again." >&2
    echo "Nothing was stopped; your other apps are untouched." >&2
    exit 1
fi
port_error() {
    local label="$1" base="$2" holder=""
    holder="$(port_holder "${base}" 2>/dev/null || true)"
    echo "ERROR: no free ${label} port from ${base} (+${PORT_WALK})." >&2
    echo "Every port ${base}..$((base + PORT_WALK - 1)) answered as busy." >&2
    [ -n "${holder}" ] && echo "Port ${base} holder: ${holder}" >&2
    echo "Next step: close the app holding those ports, or pick a new base:" >&2
    echo "  DEOSHOP_BE_PORT=5109 DEOSHOP_FE_PORT=3109 ./start.sh --build" >&2
    echo "DeoShop never stops another app to free a port." >&2
    exit 1
}
BE_PORT="$(resolve_port "${BASE_BE_PORT}")" || port_error "backend" "${BASE_BE_PORT}"
FE_PORT="$(resolve_port "${BASE_FE_PORT}")" || port_error "frontend" "${BASE_FE_PORT}"
if [ "${FE_PORT}" = "${BE_PORT}" ]; then
    FE_PORT="$(resolve_port $((FE_PORT + 1)))" || port_error "frontend" "${BASE_FE_PORT}"
fi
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
    # +1 retry: if Docker still says a port is taken (probe/Docker can
    # disagree on Windows, or a holder appeared after the check), bump
    # the named port, re-resolve both, retry — bounded 10, plain busy
    # words, never stop the other app.
    attempt=0
    while :; do
        UP_LOG="$(mktemp)"; rc=0
        if [ "${NO_BUILD}" = true ]; then
            run_bounded 900 docker compose up -d --no-build >"${UP_LOG}" 2>&1 || rc=$?
        else
            run_bounded 900 docker compose up -d >"${UP_LOG}" 2>&1 || rc=$?
        fi
        cat "${UP_LOG}"
        if [ "${rc}" -eq 0 ]; then rm -f "${UP_LOG}"; break; fi
        if [ "${rc}" -eq 124 ]; then
            rm -f "${UP_LOG}"
            echo "ERROR: Docker took too long to start and this stopped waiting. Check Docker Desktop, then retry — or ./start.sh --native." >&2
            exit 1
        fi
        if grep -qiE "port is already allocated|address already in use|bind.*failed|ports are not available" "${UP_LOG}" \
            && [ "${attempt}" -lt 10 ]; then
            attempt=$((attempt + 1)); bumped=""
            if grep -q ":${FE_PORT}" "${UP_LOG}"; then
                echo "Frontend port ${FE_PORT} is busy — using $((FE_PORT + 1)) instead. Nothing else was stopped."
                BASE_FE_PORT=$((FE_PORT + 1)); bumped=1
            fi
            if grep -q ":${BE_PORT}" "${UP_LOG}"; then
                echo "Backend port ${BE_PORT} is busy — using $((BE_PORT + 1)) instead. Nothing else was stopped."
                BASE_BE_PORT=$((BE_PORT + 1)); bumped=1
            fi
            if [ -z "${bumped}" ]; then
                echo "A port is busy — adding one and retrying. Nothing else was stopped."
                BASE_FE_PORT=$((FE_PORT + 1)); BASE_BE_PORT=$((BE_PORT + 1))
            fi
            rm -f "${UP_LOG}"
            run_bounded 120 run_bounded 120 docker compose down >/dev/null 2>&1 || true
            BE_PORT="$(resolve_port "${BASE_BE_PORT}")" || port_error "backend" "${BASE_BE_PORT}"
            FE_PORT="$(resolve_port "${BASE_FE_PORT}")" || port_error "frontend" "${BASE_FE_PORT}"
            if [ "${FE_PORT}" = "${BE_PORT}" ]; then
                FE_PORT="$(resolve_port $((FE_PORT + 1)))" || port_error "frontend" "${BASE_FE_PORT}"
            fi
            export DEOSHOP_BE_PORT="${BE_PORT}" DEOSHOP_FE_PORT="${FE_PORT}"
            { echo "DEOSHOP_MODE=docker"; echo "DEOSHOP_BE_PORT=${BE_PORT}"; echo "DEOSHOP_FE_PORT=${FE_PORT}"; } > "${SESSION_FILE}"
            continue
        fi
        rm -f "${UP_LOG}"
        echo "ERROR: 'docker compose up' failed. Is Docker Desktop running? Or run ./start.sh --native." >&2
        exit 1
    done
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
        if curl -s -f --connect-timeout 2 --max-time 3 "$url" >/dev/null 2>&1; then return 0; fi
        sleep 1; tries=$((tries + 1))
    done
    return 1
}
fail_startup() {
    if [ "${TEST_REQUESTED}" = true ]; then echo "STARTUP TEST FAILED" >&2;
    else echo "DeoShop failed to come up; stopping what was started." >&2; fi
    if [ "${DOCKER_MODE}" = "docker" ]; then
        run_bounded 20 docker compose logs --tail 20 >&2 || true
        run_bounded 120 docker compose down >/dev/null 2>&1 || true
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
        if curl -s --connect-timeout 2 --max-time 3 "http://127.0.0.1:${FE_PORT}/api/health" | grep -Eq '"app": ?"DeoShop"'; then paired=1; break; fi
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
