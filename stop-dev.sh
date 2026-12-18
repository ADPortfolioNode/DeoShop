#!/usr/bin/env bash
# Stop exactly this DeoShop session (from /tmp/deoshop-session.env).
# Never touches another app's processes. Data is kept.
set -u
SESSION_FILE="/tmp/deoshop-session.env"

stop_pid() {
    local pid=$1
    [ -n "$pid" ] || return 0
    kill "$pid" 2>/dev/null || true
    case "${OSTYPE:-}" in
        msys*|cygwin*) taskkill //PID "$pid" //F >/dev/null 2>&1 || true ;;
    esac
}

if [ -f "$SESSION_FILE" ]; then
    # shellcheck disable=SC1090
    . "$SESSION_FILE"
    if [ "${DEOSHOP_MODE:-}" = "docker" ]; then
        docker compose down >/dev/null 2>&1 || true
    else
        stop_pid "${DEOSHOP_BE_PID:-}"
        stop_pid "${DEOSHOP_FE_PID:-}"
        # Vite spawns esbuild helpers; end any stragglers that belong to
        # THIS frontend folder only. The folder path comes BEFORE vite in
        # the process command line (node .../DeoShop/frontend/.../vite),
        # and the folder is spelled DeoShop on Deo's machine — match the
        # folder first, either case, then vite or esbuild.
        pkill -f "[Dd]eo[Ss]hop.*(vite|esbuild)" 2>/dev/null || true
    fi
    rm -f "$SESSION_FILE" /tmp/deoshop-be.pid /tmp/deoshop-fe.pid
    echo "DeoShop stopped (data kept)."
else
    echo "DeoShop: no session file — nothing to stop."
fi
