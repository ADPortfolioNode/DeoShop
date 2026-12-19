"""WiFi phone link on start (Deo, 2026-12-19: "wifi links for all
pocketpro"): ./start.sh prints, next to the localhost ready URL,

    Open on your phone (same WiFi): http://<lan-ip>:<frontend-port>

with the actually-resolved frontend port. LAN detection is
cross-platform (Windows PowerShell/ipconfig, macOS getifaddr, Linux
ip route/hostname), ignores loopback/APIPA/virtual adapters, and falls
back honestly when no address is found — never an invented IP. The
frontend binds 0.0.0.0 so the phone can open it; the backend stays
loopback/proxied and is never exposed directly on the LAN.
"""

import os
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


def run_helper(helper, stdin_text):
    """Source start.sh (helpers only) and run one LAN parser on a fixture."""
    proc = subprocess.run(
        ["bash", "-c",
         'export DEOSHOP_START_SH_SOURCE_ONLY=1; source "$1"; shift; "$@"',
         "bash", str(REPO / "start.sh"), helper],
        input=stdin_text, capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


WINDOWS_IPCONFIG = """Windows IP Configuration


Ethernet adapter vEthernet (WSL):

   Connection-specific DNS Suffix  . :
   IPv4 Address. . . . . . . . . . . : 172.28.112.1
   Subnet Mask . . . . . . . . . . . : 255.255.240.0
   Default Gateway . . . . . . . . . :

Wireless LAN adapter Wi-Fi:

   Connection-specific DNS Suffix  . : home
   IPv4 Address. . . . . . . . . . . : 192.168.1.42
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Default Gateway . . . . . . . . . : 192.168.1.1

Ethernet adapter Ethernet:

   Media State . . . . . . . . . . . : Media disconnected
   Connection-specific DNS Suffix  . :

Ethernet adapter Bluetooth Network Connection:

   IPv4 Address. . . . . . . . . . . : 169.254.10.5
"""


def test_windows_ipconfig_picks_wifi_over_virtual_and_apipa():
    assert run_helper("parse_ipconfig_lan_ip", WINDOWS_IPCONFIG) == "192.168.1.42"


def test_windows_ipconfig_only_virtual_or_apipa_finds_nothing():
    fixture = """Windows IP Configuration

Ethernet adapter vEthernet (Default Switch):
   IPv4 Address. . . . . . . . . . . : 172.20.0.1

Wireless LAN adapter Wi-Fi:
   IPv4 Address. . . . . . . . . . . : 169.254.99.1
"""
    assert run_helper("parse_ipconfig_lan_ip", fixture) == ""


def test_powershell_alias_list_picks_wifi():
    fixture = "vEthernet (WSL)|172.28.112.1\nEthernet|10.0.0.5\nWi-Fi|192.168.1.42\n"
    assert run_helper("parse_alias_ip_list", fixture) == "192.168.1.42"


def test_linux_ip_route_src_is_the_lan_address():
    fixture = "1.1.1.1 via 192.168.1.1 dev wlan0 src 192.168.1.42 uid 1000\n    cache\n"
    assert run_helper("parse_ip_route_lan_ip", fixture) == "192.168.1.42"


def test_linux_hostname_list_skips_docker_cgnat_loopback():
    # hostname -I order is not trusted: 192.168 wins over docker's 172.17,
    # Tailscale CGNAT and loopback are never the phone address.
    fixture = "172.17.0.1 100.100.1.2 127.0.0.1 192.168.1.42\n"
    assert run_helper("pick_lan_ip_from_list", fixture) == "192.168.1.42"


def test_linux_ip_addr_skips_docker_bridge():
    fixture = (
        "2: docker0    inet 172.17.0.1/16 brd 172.17.255.255 scope global docker0\n"
        "3: wlan0    inet 192.168.1.42/24 brd 192.168.1.255 scope global wlan0\n"
    )
    assert run_helper("parse_ip_addr_lan_ip", fixture) == "192.168.1.42"


def test_macos_getifaddr_single_address():
    # `ipconfig getifaddr en0` prints just the address (or nothing).
    assert run_helper("pick_lan_ip_from_list", "192.168.1.42\n") == "192.168.1.42"
    text = read("start.sh")
    assert "ipconfig getifaddr" in text
    assert "en0" in text and "en1" in text


def test_no_usable_address_finds_nothing_never_invents():
    assert run_helper("pick_lan_ip_from_list", "127.0.0.1 169.254.1.1 0.0.0.0\n") == ""
    assert run_helper("pick_lan_ip_from_list", "") == ""
    assert run_helper("pick_lan_ip_from_list", "999.1.1.1 not-an-ip\n") == ""


def test_start_prints_phone_line_with_resolved_port_and_fallback():
    text = read("start.sh")
    # Exact plain line, resolved frontend port (port+1 standard unchanged).
    assert "Open on your phone (same WiFi): http://${lan_ip}:${FE_PORT}" in text
    # Honest fallback, exact words.
    assert ("could not find your WiFi address — use the localhost link "
            "on this computer") in text
    # Same-WiFi exposure said plainly where Deo sees it.
    assert "Anyone on the same WiFi can open that link too" in text
    # Identity check still runs before the ready/WiFi lines are printed:
    # the pairing check appears before print_success in the file.
    assert text.index('"app": ?"DeoShop"') < text.index("Open on your phone")
    # Cross-platform detection routes are all present and bounded.
    for marker in ("Get-NetIPAddress", "ipconfig.exe", "parse_ipconfig_lan_ip",
                   "ip route get", "hostname -I", "run_bounded"):
        assert marker in text, marker


def test_frontend_binds_all_interfaces_backend_stays_local():
    vite = read("frontend/vite.config.js")
    assert 'server: { host: "0.0.0.0"' in vite
    assert 'preview: { host: "0.0.0.0"' in vite
    start = read("start.sh")
    # Native backend stays on loopback; only the frontend is LAN-facing.
    assert "uvicorn backend.main:app --host 127.0.0.1" in start
    compose = read("docker-compose.yml")
    assert '"0.0.0.0:${DEOSHOP_FE_PORT:-3009}:3009"' in compose
    assert '"127.0.0.1:${DEOSHOP_BE_PORT:-5009}:5009"' in compose
    # Docker frontend image already previews on all interfaces.
    assert '"--host", "0.0.0.0"' in read("frontend/Dockerfile")


def test_readme_documents_phone_link_and_same_wifi_warning():
    readme = read("README.md")
    assert "Open on your phone (same WiFi):" in readme
    assert "Anyone on the same WiFi can open that link too" in readme
    assert "not exposed on the LAN" in readme


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()
    return ip if not ip.startswith("127.") else None


_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _wait_body(url, timeout=40):
    for _ in range(timeout * 2):
        time.sleep(0.5)
        try:
            with _NO_PROXY.open(url, timeout=2) as r:
                return r.read().decode()
        except Exception:
            continue
    return None


def test_frontend_reachable_via_lan_ip_backend_not_direct(fresh_data_dir):
    """Real path: frontend on 0.0.0.0 answers through this machine's
    non-loopback address (the phone link), identity through the proxy;
    the backend port does NOT answer on the LAN address directly."""
    if os.name != "posix":
        pytest.skip("posix only")
    lan = _lan_ip()
    if not lan:
        pytest.skip("no non-loopback interface here")
    vite = REPO / "frontend" / "node_modules" / ".bin" / "vite"
    if not vite.exists() or not (REPO / "frontend" / "dist" / "index.html").exists():
        pytest.skip("frontend deps/build missing (run npm ci && npm run build)")
    be_port, fe_port = _free_port(), _free_port()
    env = {"DEOSHOP_DATA_DIR": str(fresh_data_dir), "PATH": "/usr/bin:/bin"}
    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app",
         "--host", "127.0.0.1", "--port", str(be_port)],
        cwd=str(REPO), env={**os.environ, **env},
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    preview = None
    try:
        assert _wait_body(f"http://127.0.0.1:{be_port}/api/health") is not None
        preview = subprocess.Popen(
            [str(vite), "preview", "--port", str(fe_port), "--host", "0.0.0.0"],
            cwd=str(REPO / "frontend"),
            env={**os.environ, "DEOSHOP_BE_PORT": str(be_port),
                 "DEOSHOP_FE_PORT": str(fe_port),
                 "DEOSHOP_BE_HOST": "127.0.0.1"},
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        # The phone-link address itself. Some sandboxes (this VM) block
        # connecting to their own LAN address even while listening on
        # 0.0.0.0; there the 127.0.0.2 alias proves the same thing — an
        # all-interfaces bind answers on it, a 127.0.0.1-only bind does
        # not (verified: loopback-only server refuses 127.0.0.2).
        body = _wait_body(f"http://{lan}:{fe_port}/api/health", timeout=8)
        via = lan
        if body is None:
            via = "127.0.0.2"
            body = _wait_body(f"http://{via}:{fe_port}/api/health", timeout=15)
        assert body is not None, "frontend did not answer off 127.0.0.1"
        assert '"app":"DeoShop"' in body.replace(" ", "")
        # Backend direct off loopback: refused — proxy only, never LAN.
        with pytest.raises(Exception):
            _NO_PROXY.open(f"http://{via}:{be_port}/api/health", timeout=3)
    finally:
        for proc in (preview, backend):
            if proc is not None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
