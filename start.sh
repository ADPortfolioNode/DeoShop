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
# On success it also prints a phone link for the same WiFi
# (http://<lan-ip>:<frontend-port>, resolved port). The frontend binds
# 0.0.0.0 so the phone can open it; the backend stays on 127.0.0.1 and is
# reached only through the frontend proxy, so anyone on the same WiFi who
# opens the phone link can use the app — trusted networks only.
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

# --- WiFi / LAN address for the phone link ---
# Detection is best-effort and never fatal: no usable address means the
# honest fallback line, never an invented IP. Loopback, APIPA
# (169.254.x.x), CGNAT/Tailscale (100.64-127.x.x) and virtual adapters
# (WSL, Hyper-V, Docker, VMware, VPN tunnels...) are ignored — a phone on
# the same WiFi cannot reach any of those. DEOSHOP_LAN_IP overrides
# detection when it holds a usable address (detection picked wrong, or a
# fixed address is preferred).
lan_ip_usable() {
    local ip="$1" o o1 o2 o3 o4 rest
    case "$ip" in
        *[!0-9.]*|'') return 1 ;;
    esac
    o1="${ip%%.*}"; rest="${ip#*.}"
    [ "$rest" != "$ip" ] || return 1
    o2="${rest%%.*}"; rest="${rest#*.}"
    o3="${rest%%.*}"; o4="${rest#*.}"
    case "$o4" in *.*|'') return 1 ;; esac
    for o in "$o1" "$o2" "$o3" "$o4"; do
        case "$o" in ''|*[!0-9]*) return 1 ;; esac
        [ "$((10#$o))" -le 255 ] || return 1
    done
    o1=$((10#$o1)); o2=$((10#$o2))
    [ "$o1" -eq 0 ] && return 1                 # 0.x.x.x unspecified
    [ "$o1" -eq 127 ] && return 1               # loopback
    [ "$o1" -ge 224 ] && return 1               # multicast / reserved / broadcast
    [ "$o1" -eq 169 ] && [ "$o2" -eq 254 ] && return 1   # APIPA link-local
    [ "$o1" -eq 100 ] && [ "$o2" -ge 64 ] && [ "$o2" -le 127 ] && return 1  # CGNAT / Tailscale
    [ "$o1" -eq 192 ] && [ "$o2" -eq 0 ] && return 1     # 192.0.x special-use
    return 0
}

# Score a candidate so the real WiFi/Ethernet address wins over a stray
# one: private ranges first (192.168 > 10 > 172.16-31), WiFi-named
# adapters over Ethernet over unnamed. Echoes -1 for unusable/virtual.
lan_ip_score() {
    local ip="$1" adapter="${2:-}" score=10 o1 o2
    lan_ip_usable "$ip" || { echo -1; return 0; }
    case "$adapter" in
        *virtual*|*vmware*|*virtualbox*|*hyper-v*|*vethernet*|*docker*|*wsl*|\
        *loopback*|*bluetooth*|*tunnel*|*tailscale*|*zerotier*|*hamachi*|\
        *pseudo*|*teredo*|*isatap*|*vpn*|*veth*|*virbr*|*br-*|*tun*|*tap*|*wg*)
            echo -1; return 0 ;;
    esac
    o1="${ip%%.*}"; o2="${ip#*.}"; o2="${o2%%.*}"
    o1=$((10#$o1)); o2=$((10#$o2))
    if [ "$o1" -eq 192 ] && [ "$o2" -eq 168 ]; then score=100;
    elif [ "$o1" -eq 10 ]; then score=90;
    elif [ "$o1" -eq 172 ] && [ "$o2" -ge 16 ] && [ "$o2" -le 31 ]; then score=80; fi
    case "$adapter" in
        *wi-fi*|*wifi*|*wireless*|*wlan*) score=$((score + 30)) ;;
        *ethernet*|*eth*|*en0*|*en1*) score=$((score + 20)) ;;
    esac
    echo "$score"
}

# stdin: whitespace-separated addresses (hostname -I, ipconfig getifaddr,
# PowerShell plain list). Echoes the best usable one, or nothing.
pick_lan_ip_from_list() {
    local best="" best_score=-1 tok score
    for tok in $(cat); do
        tok="$(printf '%s' "$tok" | tr -d ',;()[]')"
        score="$(lan_ip_score "$tok" "")"
        if [ "$score" -gt "$best_score" ]; then best="$tok"; best_score="$score"; fi
    done
    [ "$best_score" -ge 0 ] && printf '%s\n' "$best"
    return 0
}

# stdin: "adapter alias|192.168.1.42" lines (PowerShell Get-NetIPAddress).
parse_alias_ip_list() {
    local best="" best_score=-1 line alias ip score
    while IFS= read -r line; do
        case "$line" in *'|'*) ;; *) continue ;; esac
        alias="$(printf '%s' "${line%%|*}" | tr '[:upper:]' '[:lower:]')"
        ip="$(printf '%s' "${line##*|}" | tr -d ' \r')"
        score="$(lan_ip_score "$ip" "$alias")"
        if [ "$score" -gt "$best_score" ]; then best="$ip"; best_score="$score"; fi
    done
    [ "$best_score" -ge 0 ] && printf '%s\n' "$best"
    return 0
}

# stdin: Windows `ipconfig` output. Adapter headers name the interface;
# the IPv4 line under each header is its address. Virtual adapters and
# APIPA/loopback addresses are skipped, WiFi wins over Ethernet.
parse_ipconfig_lan_ip() {
    local best="" best_score=-1 line lower adapter="" ip score
    while IFS= read -r line; do
        lower="$(printf '%s' "$line" | tr '[:upper:]' '[:lower:]' | tr -d '\r')"
        case "$lower" in
            *adapter*:)
                case "$line" in ' '*|$'\t'*) ;; *) adapter="$lower" ;; esac
                continue ;;
        esac
        case "$lower" in
            *ipv4*address*:*|*ip\ address*:*)
                ip="${lower##*:}"
                ip="$(printf '%s' "$ip" | tr -d ' ()preferred')"
                score="$(lan_ip_score "$ip" "$adapter")"
                if [ "$score" -gt "$best_score" ]; then best="$ip"; best_score="$score"; fi
                ;;
        esac
    done
    [ "$best_score" -ge 0 ] && printf '%s\n' "$best"
    return 0
}

# stdin: Linux `ip route get ...` output; the address after "src" is the
# one the default route actually uses — the right LAN address.
parse_ip_route_lan_ip() {
    local tok prev=""
    for tok in $(cat); do
        if [ "$prev" = "src" ]; then
            if lan_ip_usable "$tok"; then printf '%s\n' "$tok"; fi
            return 0
        fi
        prev="$tok"
    done
    return 0
}

# stdin: Linux `ip -4 -o addr show scope global` output. The device name
# rides on each line, so docker0/veth/bridge addresses can be skipped.
parse_ip_addr_lan_ip() {
    local best="" best_score=-1 line dev ip score
    while IFS= read -r line; do
        dev="$(printf '%s' "$line" | awk '{print $2}')"
        ip="$(printf '%s' "$line" | awk '{for (i=1;i<=NF;i++) if ($i=="inet") {print $(i+1); exit}}')"
        ip="${ip%%/*}"
        [ -n "$ip" ] || continue
        score="$(lan_ip_score "$ip" "$(printf '%s' "$dev" | tr '[:upper:]' '[:lower:]')")"
        if [ "$score" -gt "$best_score" ]; then best="$ip"; best_score="$score"; fi
    done
    [ "$best_score" -ge 0 ] && printf '%s\n' "$best"
    return 0
}

run_bounded() {
    local secs="$1"; shift
    if command -v timeout >/dev/null 2>&1; then timeout "$secs" "$@";
    else "$@"; fi
}

# Echo this computer's LAN address, or nothing when none is found.
# Cross-platform: Windows Git Bash (PowerShell, then ipconfig), macOS
# (ipconfig getifaddr en0/en1), Linux (ip route src, then hostname -I).
detect_lan_ip() {
    local ip="" os iface
    if [ -n "${DEOSHOP_LAN_IP:-}" ] && lan_ip_usable "${DEOSHOP_LAN_IP}"; then
        printf '%s\n' "${DEOSHOP_LAN_IP}"; return 0
    fi
    os="$(uname -s 2>/dev/null || echo unknown)"
    case "$os" in
        MINGW*|MSYS*|CYGWIN*)
            if command -v powershell.exe >/dev/null 2>&1; then
                ip="$(run_bounded 10 powershell.exe -NoProfile -NonInteractive -Command \
                    "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { \$_.IPAddress -notlike '169.254.*' -and \$_.IPAddress -ne '127.0.0.1' } | ForEach-Object { \$_.InterfaceAlias + '|' + \$_.IPAddress }" \
                    2>/dev/null | parse_alias_ip_list || true)"
                [ -n "$ip" ] && { printf '%s\n' "$ip"; return 0; }
            fi
            if command -v ipconfig.exe >/dev/null 2>&1; then
                ip="$(run_bounded 10 ipconfig.exe 2>/dev/null | parse_ipconfig_lan_ip || true)"
                [ -n "$ip" ] && { printf '%s\n' "$ip"; return 0; }
            fi
            if command -v ipconfig >/dev/null 2>&1; then
                ip="$(run_bounded 10 ipconfig 2>/dev/null | parse_ipconfig_lan_ip || true)"
                [ -n "$ip" ] && { printf '%s\n' "$ip"; return 0; }
            fi
            ;;
        Darwin)
            for iface in en0 en1 en2; do
                ip="$(run_bounded 5 ipconfig getifaddr "$iface" 2>/dev/null | pick_lan_ip_from_list || true)"
                [ -n "$ip" ] && { printf '%s\n' "$ip"; return 0; }
            done
            ;;
        Linux)
            if command -v ip >/dev/null 2>&1; then
                ip="$(run_bounded 5 ip route get 1.1.1.1 2>/dev/null | parse_ip_route_lan_ip || true)"
                [ -n "$ip" ] && { printf '%s\n' "$ip"; return 0; }
                ip="$(run_bounded 5 ip -4 -o addr show scope global 2>/dev/null | parse_ip_addr_lan_ip || true)"
                [ -n "$ip" ] && { printf '%s\n' "$ip"; return 0; }
            fi
            if command -v hostname >/dev/null 2>&1; then
                ip="$(run_bounded 5 hostname -I 2>/dev/null | pick_lan_ip_from_list || true)"
                [ -n "$ip" ] && { printf '%s\n' "$ip"; return 0; }
            fi
            ;;
        *)
            if command -v hostname >/dev/null 2>&1; then
                ip="$(run_bounded 5 hostname -I 2>/dev/null | pick_lan_ip_from_list || true)"
                [ -n "$ip" ] && { printf '%s\n' "$ip"; return 0; }
            fi
            ;;
    esac
    return 0
}

# Test hook: sourcing with DEOSHOP_START_SH_SOURCE_ONLY=1 loads only the
# helpers above (the LAN parsers are fixture-tested that way).
if [ "${DEOSHOP_START_SH_SOURCE_ONLY:-}" = "1" ]; then
    return 0 2>/dev/null || exit 0
fi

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
    if [ -n "${venv_py}" ] && "${venv_py}" -c "import sys" >/dev/null 2>&1; then
        PROBE_PY=("${venv_py}"); PROBE_MODE="python"; return 0
    fi
    if find_python; then PROBE_PY=("${PY_CMD[@]}"); PROBE_MODE="python"; return 0; fi
    if command -v powershell.exe >/dev/null 2>&1; then PROBE_MODE="powershell"; return 0; fi
    if command -v pwsh >/dev/null 2>&1; then PROBE_MODE="pwsh"; return 0; fi
    return 1
}

port_free() {
    # Bind 0.0.0.0, not 127.0.0.1: a holder on any interface (a Docker
    # 0.0.0.0 host mapping, a LAN IP) holds the port for us too, and a
    # 127.0.0.1-only test misses it. SO_REUSEADDR only off Windows:
    # there it lets a second bind succeed over a live holder (false
    # "free"); on POSIX it stops a TIME_WAIT remnant reading as held.
    resolve_probe || return 2
    if [ "${PROBE_MODE}" = "python" ]; then
        "${PROBE_PY[@]}" - "$1" <<'PYEOF' 2>/dev/null
import socket, sys
s = socket.socket()
if sys.platform != "win32":
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    s.bind(("0.0.0.0", int(sys.argv[1])))
    sys.exit(0)
except OSError:
    sys.exit(1)
finally:
    s.close()
PYEOF
        return $?
    fi
    local ps="powershell.exe"; [ "${PROBE_MODE}" = "pwsh" ] && ps="pwsh"
    "${ps}" -NoProfile -NonInteractive -Command \
        "try { \$l=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Any,$1); \$l.Start(); \$l.Stop(); exit 0 } catch { exit 1 }" \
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
    # Bounded: Docker Desktop stopped/still-starting must not hang here.
    command -v docker >/dev/null 2>&1 || return 1
    if command -v timeout >/dev/null 2>&1; then
        timeout 15 docker compose version >/dev/null 2>&1 && timeout 15 docker info >/dev/null 2>&1
    else
        docker compose version >/dev/null 2>&1 && docker info >/dev/null 2>&1
    fi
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
        if curl -s -f --connect-timeout 2 --max-time 3 "$url" >/dev/null 2>&1; then return 0; fi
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
    local lan_ip; lan_ip="$(detect_lan_ip || true)"
    if [ -n "${lan_ip}" ]; then
        echo "  Open on your phone (same WiFi): http://${lan_ip}:${FE_PORT}"
        echo "  Anyone on the same WiFi can open that link too — only use it on a network you trust."
    else
        echo "  Open on your phone (same WiFi): could not find your WiFi address — use the localhost link on this computer"
    fi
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
