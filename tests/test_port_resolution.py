"""Port-selection regression tests: the resolver rules in start.sh /
stop-dev.sh / docker-compose.yml, tested against the live files.

These guard the silo-safe rules: container ports never change, the stop
pattern only matches this stack's own processes, and `vite preview`
proxies /api to the backend (the pairing path Docker mode relies on).
"""

import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def read(rel):
    return (REPO / rel).read_text()


def test_compose_frontend_proxy_uses_container_port():
    text = read("docker-compose.yml")
    # The frontend container proxies to the backend INSIDE the container
    # network, where it always listens on 5009 — the bumped HOST port must
    # never be passed in here.
    assert "- DEOSHOP_BE_PORT=5009" in text
    frontend = text.split("frontend:")[1]
    assert "${DEOSHOP_BE_PORT" not in frontend
    # Host side still bumps; container side stays 5009. Both host ports
    # are loopback-only (localhost only, never exposed on the network).
    assert '"127.0.0.1:${DEOSHOP_BE_PORT:-5009}:5009"' in text
    assert '"127.0.0.1:${DEOSHOP_FE_PORT:-3009}:3009"' in text
    assert '"0.0.0.0:' not in text


def _pkill_pattern():
    text = read("stop-dev.sh")
    m = re.search(r'pkill -f "([^"]+)"', text)
    assert m, "stop-dev.sh must carry a pkill -f pattern"
    return m.group(1)


def _spawn_fake_cmdline(argv0):
    # Runs `sleep` with a faked argv[0], so pgrep -f sees the given cmdline.
    return subprocess.Popen(
        ["bash", "-c", 'exec -a "$0" sleep "$@"', argv0, "120"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def test_stop_pattern_matches_own_stack_only():
    pattern = _pkill_pattern()
    own_vite = _spawn_fake_cmdline(
        "node /tmp/DeoShop/frontend/node_modules/.bin/vite"
    )
    own_esbuild = _spawn_fake_cmdline(
        "/tmp/deoshop/frontend/node_modules/@esbuild/linux-x64/bin/esbuild"
        " --service=0.21.5 --ping"
    )
    foreign_vite = _spawn_fake_cmdline(
        "node /tmp/pocketprows/frontend/node_modules/.bin/vite"
    )
    try:
        time.sleep(0.3)
        out = subprocess.run(
            ["pgrep", "-f", pattern], capture_output=True, text=True
        )
        matched = {int(x) for x in out.stdout.split()}
        assert own_vite.pid in matched, "pattern must match own vite (DeoShop spelling)"
        assert own_esbuild.pid in matched, "pattern must match own esbuild helper"
        assert foreign_vite.pid not in matched, "pattern must not match another app's vite"
    finally:
        for p in (own_vite, own_esbuild, foreign_vite):
            p.terminate()
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _wait_body(url, timeout=40):
    for _ in range(timeout * 2):
        time.sleep(0.5)
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                return r.read().decode()
        except Exception:
            continue
    return None


def test_preview_proxies_api_to_backend(fresh_data_dir):
    """`vite preview` (what Docker mode runs) must proxy /api to the
    backend — the pairing check start.sh runs through the frontend."""
    if os.name != "posix":
        pytest.skip("posix only")
    vite = REPO / "frontend" / "node_modules" / ".bin" / "vite"
    if not vite.exists():
        pytest.skip("frontend deps not installed (run npm ci)")
    if not (REPO / "frontend" / "dist" / "index.html").exists():
        pytest.skip("frontend not built (run npm run build)")
    be_port = _free_port()
    env = {"DEOSHOP_DATA_DIR": str(fresh_data_dir), "PATH": "/usr/bin:/bin"}
    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app",
         "--host", "127.0.0.1", "--port", str(be_port)],
        cwd=str(REPO),
        env={**os.environ, **env},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        body = _wait_body(f"http://127.0.0.1:{be_port}/api/health")
        assert body is not None, "backend did not answer /api/health"
        fe_port = _free_port()
        fe_env = {
            **os.environ,
            "DEOSHOP_BE_PORT": str(be_port),
            "DEOSHOP_BE_HOST": "127.0.0.1",
        }
        preview = subprocess.Popen(
            [str(vite), "preview", "--port", str(fe_port),
             "--host", "127.0.0.1"],
            cwd=str(REPO / "frontend"),
            env=fe_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            body = _wait_body(f"http://127.0.0.1:{fe_port}/api/health")
            assert body is not None, "preview did not answer /api/health"
            assert '"app":"DeoShop"' in body.replace(" ", "")
        finally:
            preview.terminate()
            try:
                preview.wait(timeout=5)
            except subprocess.TimeoutExpired:
                preview.kill()
    finally:
        backend.terminate()
        try:
            backend.wait(timeout=5)
        except subprocess.TimeoutExpired:
            backend.kill()


def test_port_probe_never_hardcodes_python3():
    """Windows Git Bash `python3` is the Microsoft Store stub: it cannot
    run code, so a hardcoded probe reads every port as busy and startup
    dies with 'no free backend port' on a free machine (2026-12-18)."""
    text = read("start.sh")
    assert "python3 - " not in text
    assert "resolve_probe" in text
    assert "probe_self_test" in text
    # Untestable is its own plain error, never reported as busy ports.
    assert "could not test which ports are free" in text
    # PowerShell bind-test fallback for Windows without working Python.
    assert "TcpListener" in text


def test_port_walk_wide_and_error_is_plain():
    text = read("start.sh")
    m = re.search(r"PORT_WALK=(\d+)", text)
    assert m and int(m.group(1)) >= 50
    assert "never stops another app" in text
    assert "DEOSHOP_BE_PORT=" in text  # exact next step in the error


def test_reuseaddr_not_on_windows_and_curl_bounded():
    text = read("start.sh")
    # SO_REUSEADDR on Windows lets a bind succeed over a live holder.
    assert 'sys.platform != "win32"' in text
    # Health waits bounded: a hanging server must not lock startup.
    assert "--connect-timeout 2 --max-time 3" in text


def test_port_standard_shape():
    text = (REPO / "start.sh").read_text()
    assert 'for host in ("0.0.0.0", "127.0.0.1")' in text
    assert "run_bounded 5" in text  # stub-safe proven Python
    assert "port is already allocated" in text  # compose-up +1 retry
    assert "is busy — using" in text
