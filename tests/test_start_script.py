"""Start-script guard: every shell script in the repo must parse.

Deo's machine died 2026-12-29 with
``./start.sh: line 19: syntax error near unexpected token `)'`` on a
mangled comment line (``eeps running either way)``) while main's
start.sh was clean — his local copy had diverged/corrupted and no
suite parsed the start script, so nothing caught it. These tests
parse every .sh file, refuse CRLF endings, and pin the usage header
as comments, so a broken start path fails here, not on Deo's screen.
"""

import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def shell_scripts():
    scripts = sorted(
        p for p in REPO.rglob("*.sh")
        if ".venv" not in p.parts and "node_modules" not in p.parts
    )
    assert scripts, "no shell scripts found — start path missing"
    assert REPO / "start.sh" in scripts
    return scripts


def test_every_shell_script_parses():
    bash = shutil.which("bash")
    assert bash, "bash not available to parse shell scripts"
    for script in shell_scripts():
        result = subprocess.run(
            [bash, "-n", str(script)], capture_output=True, text=True
        )
        assert result.returncode == 0, (
            f"{script.relative_to(REPO)} does not parse:\n{result.stderr}"
        )


def test_shell_scripts_have_lf_endings():
    for script in shell_scripts():
        data = script.read_bytes()
        assert b"\r\n" not in data, (
            f"{script.relative_to(REPO)} has CRLF endings; "
            ".gitattributes pins *.sh to eol=lf"
        )


def test_start_sh_usage_header_is_comments():
    lines = (REPO / "start.sh").read_text().splitlines()
    assert lines[0].startswith("#!"), "start.sh must start with a shebang"
    header = []
    for line in lines[1:]:
        if not line.startswith("#"):
            break
        header.append(line)
    assert header, "start.sh usage header missing"
    # The exact line that died on Deo's machine must stay a comment.
    assert any("keeps running either way" in line for line in header), (
        "usage header lost the --test line or it stopped being a comment"
    )
