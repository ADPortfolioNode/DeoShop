from pathlib import Path
APP = (Path(__file__).parent.parent / "frontend/src/App.jsx").read_text()
def test_deos_workflow_is_the_home_flow():
    assert "Step 1" in APP and "Find items" in APP
    assert "Step 2" in APP and "Select items" in APP
    assert "Step 3" in APP and "Find buyers" in APP
    assert "Select all" in APP and "Select none" in APP and "selected" in APP
    assert "including wholesale" in APP
    assert "Flip workflow" in APP
    assert "1 Find items → 2 Find buyers" in APP
def test_autoload_menu_sources():
    for s in ["Autoload menu", "Google Shopping", "StainlessDeoism.biz — your store",
              "Other free sources", "no free keyless API"]:
        assert s in APP, s
def test_max_active_step_min_other():
    assert "aria-expanded={step === n}" in APP
    assert "tap to open" in APP
def test_features_kept_inside_steps():
    for s in ["DeliverableFind", "FlipCart", "SalepointsTab", "WorkflowSearch"]:
        assert APP.count(s) >= 2, s
