"""Deo 2026-12-21: simplify UI — buttons and progress bars, guided
workflow. One progress bar, three big step buttons, one big Next
button; secondary tools behind More tools (simple default);
concierge next/back/progress/more-tools/simple-view run the same
handlers as the buttons."""
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
APP = (REPO / "frontend/src/App.jsx").read_text()
CSS = (REPO / "frontend/src/app.css").read_text()


def test_guide_buttons_and_progress_bar_rendered():
    for s in ["Guided flip progress", 'role="progressbar"', "aria-valuenow={prog.pct}",
              "guide-fill", "GUIDE_STEPS.map", "guide-step",
              "Next: Select items", "More tools", "Simple view",
              "showMore", "aria-expanded={showMore}"]:
        assert s in APP or s in (REPO / "frontend/src/guided.js").read_text(), s
    for s in [".guide-track", ".guide-fill", ".guide-step.current",
              ".guide-next", ".btn:disabled"]:
        assert s in CSS, s


def test_simple_default_hides_secondary_tools_not_removes():
    # Hidden behind More tools, never deleted: every tool still in app.
    assert "{showMore && (<div>" in APP
    assert "{showMore && <SalepointsTab />}" in APP
    for s in ["SourceMenu", "StainlessAutoload", "ResaleStart",
              "DeliverableFind", "WorkflowSearch", "SalepointsTab",
              "GovAuctions", "ItemSourceSearch", "ProductLoader"]:
        assert APP.count(s) >= 2, s


def test_concierge_next_back_same_handlers_as_buttons():
    # Buttons and voice/typed commands share goNext/goBack/prepareFlip.
    assert APP.count("goNext") >= 3 and APP.count("goBack") >= 3
    assert 'case "next"' in APP and 'case "back"' in APP
    assert 'case "progress"' in APP and 'case "more-tools"' in APP
    assert 'case "simple-view"' in APP
    assert "onClick={goNext}" in APP and "onClick={goBack}" in APP


def test_detail_quick_buttons_and_wholesale_progress_bars():
    for s in ['id="detail-buyers"', 'id="detail-wholesale"',
              'id="detail-salepoints"', 'id="detail-add-buyer"',
              "🤝 Find buyers", "🏭 Wholesale",
              'label="Wholesale pack ready"', 'label="Wholesale steps done"']:
        assert s in APP, s


def test_guided_logic_and_parser_in_node():
    script = """
import { workflowProgress, nextAction, backAction } from %s;
import { parseCommand } from %s;
const checks = {
  step1NoItems: nextAction({step:1,itemCount:0,selectedCount:0}).disabled === true,
  step1Next: nextAction({step:1,itemCount:53,selectedCount:0}).step === 2,
  step2Blocked: nextAction({step:2,itemCount:53,selectedCount:0}).disabled === true,
  step2Next: nextAction({step:2,itemCount:53,selectedCount:2}).action === 'find-buyers',
  step3Next: nextAction({step:3,itemCount:53,selectedCount:2}).action === 'prepare',
  step3NoSel: nextAction({step:3,itemCount:53,selectedCount:0}).step === 2,
  back1: backAction({step:1}).disabled === true,
  back3: backAction({step:3}).step === 2,
  pct1: workflowProgress({step:1,itemCount:53,selectedCount:0}).pct === 33,
  pct2: workflowProgress({step:2,itemCount:53,selectedCount:2}).pct === 67,
  pct3: workflowProgress({step:3,itemCount:53,selectedCount:2}).pct === 100,
  gateFind: workflowProgress({step:1,itemCount:53,selectedCount:0}).gates[1] === true,
  gateSelect: workflowProgress({step:2,itemCount:53,selectedCount:0}).gates[2] === false,
  gateBuyersNeverArrival: workflowProgress({step:3,itemCount:53,selectedCount:2}).gates[3] === false,
  cmdNext: parseCommand('next', [], []).action === 'next',
  cmdBack: parseCommand('go back', [], []).action === 'back',
  cmdProgress: parseCommand('where am i', [], []).action === 'progress',
  cmdMore: parseCommand('more tools', [], []).action === 'more-tools',
  cmdSimple: parseCommand('simple view', [], []).action === 'simple-view',
  cmdOldStillWorks: parseCommand('find buyers', [], []).action === 'find-buyers',
};
console.log(JSON.stringify(checks));
""" % (json.dumps(str(REPO / "frontend/src/guided.js")),
       json.dumps(str(REPO / "frontend/src/concierge.js")))
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    checks = json.loads(out.stdout.strip().splitlines()[-1])
    assert all(checks.values()), checks


def test_one_workflow_active_step_minimized_inactive_timeline():
    # One workflow per page, only active step open, inactive minimized,
    # concierge tasks render on a heard->understood->worked->next timeline.
    for s in ["one workflow, one active step", "step-minimized", "step-active",
              "Concierge task timeline", "concierge-timeline", "timelineTask",
              "setTasks"]:
        assert s in APP, s
    for s in [".step-minimized", ".timeline-node.lit", ".concierge-timeline"]:
        assert s in CSS, s
    guided = (REPO / "frontend/src/guided.js").read_text()
    assert "TIMELINE_NODES" in guided and '"heard", "understood", "worked", "next"' in guided
