"""NEXT_TOUCH 1-11 adoption (Deo 2026-12-30): brain/clones/inference/
ADD-proof/checklist/chat-inspection/preflight + WiFi verbose start.
Counts dynamic from the actual lists/tree, never hardcoded literals.
"""

import json
import subprocess
from pathlib import Path

from backend import architecture, checklist, clones, focus, inference

REPO = Path(__file__).resolve().parent.parent


def read(rel):
    return (REPO / rel).read_text()


def test_standards_numbered_sequentially_from_list():
    actions = checklist.STANDARD_ACTIONS
    assert actions
    for i, action in enumerate(actions, 1):
        assert action.startswith(f"{i} "), action
    gate = checklist.standard_checklist()
    assert gate["total"] == len(actions)
    assert gate["denise_happy"] is False  # under 100% is not done
    full = checklist.standard_checklist(done=actions)
    assert full["percent"] == 100 and full["reclaim"] is True


def test_brain_one_identity_retail_only():
    a = architecture.architecture()
    assert a["concierge"] == "DeoShop concierge"
    assert "retail" in a["scope"] and "real estate" in a["scope"]
    for part in ("brain", "body", "face", "nerves", "food"):
        assert a[part]
    assert any("ADD-proof" in p for p in a["pillars"])


def test_clone_names_exactly_five_chars_and_id_first():
    for task in ("fix search trace", "merge shop ui", "containers zip",
                 "x", ""):
        name = clones.clone_name(task)
        assert len(name) == 5, (task, name)
    first = clones.clone_name("fix search trace")
    second = clones.clone_name("fix search trace", taken=[first])
    assert len(second) == 5 and second != first
    clone = clones.make_clone("fix search trace", step="Step 1")
    report = clones.clone_report(clone, "done", done=2, total=4)
    assert report["report"].startswith(clone["id"] + ":")
    assert report["percent"] == 50 and report["reclaim"] is False
    assert clones.clone_report(clone, "done", 4, 4)["reclaim"] is True


def test_inference_cited_or_honest_none():
    hit = inference.infer("containers 11423", ["18 offers on file"],
                          ["Step 1 containers"])
    assert hit["honest_none"] is False and hit["evidence_count"] == 1
    assert hit["next_step"]
    miss = inference.infer("mystery item")
    assert miss["honest_none"] is True
    assert "nothing invented" in miss["inference"]
    assert miss["next_step"]  # never a dead end


def test_focus_add_proof_resume_park_metric():
    s = focus.focus_state(step=2, item_count=5, selected_count=0,
                          parked=["check tee"], last_action="searched")
    assert s["where"].startswith("Step 2 of")
    assert s["completed_collapsed"] and s["upcoming_minimized"]
    assert "Tick at least one" in s["next_step"]
    assert s["parked_count"] == 1 and "searched" in s["resume"]
    m = focus.goal_metric(started=4, completed=3)
    assert m["completion_rate"] == 0.75


def test_api_next_touch_endpoints(client):
    arch = client.get("/api/concierge/architecture").json()
    assert arch["app"] == "DeoShop"
    nt = client.get("/api/concierge/next-touch").json()
    assert nt["standard_count"] == len(checklist.STANDARD_ACTIONS)
    assert nt["denise_verbose"] == checklist.DENISE_VERBOSE_ACTIONS
    inf = client.post("/api/concierge/infer",
                      json={"topic": "tee", "evidence": []}).json()
    assert inf["honest_none"] is True
    clone = client.post("/api/concierge/clone",
                        json={"task": "find buyers", "done": 1,
                              "total": 2}).json()
    assert len(clone["name"]) == 5
    assert clone["report"]["percent"] == 50
    foc = client.get("/api/concierge/focus", params={"step": 1}).json()
    assert foc["next_step"]


def test_wifi_start_compose_bare_bind_verbose_network_primary():
    compose = read("docker-compose.yml")
    assert '"${DEOSHOP_BE_PORT:-5009}:5009"' in compose
    assert '"${DEOSHOP_FE_PORT:-3009}:3009"' in compose
    assert '"127.0.0.1:${DEOSHOP' not in compose
    vite = read("frontend/vite.config.js")
    assert 'host: "0.0.0.0"' in vite
    start = read("start.sh")
    assert "--host 0.0.0.0" in start
    assert '"::1"' in start and "LAN_IP" in start
    assert "[step $1]" in start
    for n in range(1, 9):
        assert f'step {n} "' in start, n
    assert "PowerShell cannot run ./start.sh" in start
    assert "values not printed" in start
    assert "identity check" in start
    assert "is busy" in start and "Nothing else was stopped" in start
    # Network primary printed before local 127 second; loopback name
    # never in a printed link (word absent from start path files).
    assert start.index("Network (share via WiFi)") < \
        start.index("Local (this computer)")
    assert "http://127.0.0.1:${FE_PORT}" in start
    for rel in ("start.sh", "docker-compose.yml",
                "frontend/vite.config.js"):
        assert "localhost" not in read(rel), rel
    # Start-script guard preserved (PR #21).
    assert "keeps running either way" in start
    assert "*.sh text eol=lf" in read(".gitattributes")


def test_chat_inspection_parser_and_clone_name_node():
    script = f"""
import {{ parseCommand }} from {json.dumps((REPO / 'frontend/src/concierge.js').as_uri())};
import {{ cloneName, timelineTask }} from {json.dumps((REPO / 'frontend/src/guided.js').as_uri())};
const out = {{
  identity: parseCommand("who are you"),
  park: parseCommand("park check the tee price"),
  recall: parseCommand("recall"),
  lost: parseCommand("what was i doing"),
  searchAsk: parseCommand("search"),
  next: parseCommand("continue"),
  nonsense: parseCommand("zzqq blorp"),
  clone: cloneName("find buyers"),
  task: timelineTask("next", "next", "ok", 2),
}};
console.log(JSON.stringify(out));
"""
    r = subprocess.run(["node", "--input-type=module", "-e", script],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["identity"]["action"] == "chat"
    assert "one concierge" in out["identity"]["reply"]
    assert out["park"] == {"action": "park",
                           "thought": "check the tee price"}
    assert out["recall"]["action"] == "recall"
    assert out["lost"]["action"] == "progress"  # resume, not search
    assert out["searchAsk"]["action"] == "search-ask"
    assert out["next"]["action"] == "next"  # continue resumes
    assert out["nonsense"]["action"] == "unknown"
    assert len(out["clone"]) == 5
    assert len(out["task"]["clone"]) == 5
    assert out["task"]["plain"].startswith(out["task"]["clone"] + ":")


def test_preflight_and_workflow_doc_present():
    assert (REPO / "scripts/workflow_preflight.py").is_file()
    doc = read("docs/BUILD_WORKFLOW.md")
    for word in ("Fresh main", "full suite once", "Denise",
                 "Preflight", "Merge once", "Reclaim last",
                 "/d/2026build/DeoShop"):
        assert word in doc, word
    from scripts.workflow_preflight import parse_checklist
    parsed = parse_checklist("- [x] a\n- [ ] merge go\n")
    assert parsed["checked"] == 1 and parsed["total"] == 2
