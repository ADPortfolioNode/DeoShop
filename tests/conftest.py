"""Fresh data dir per test, seeded from the repo's demo seed files."""

import json
import os
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SEED = REPO / "data" / "seed"


@pytest.fixture(autouse=True)
def fresh_data_dir(tmp_path, monkeypatch):
    d = tmp_path / "data"
    shutil.copytree(SEED, d)
    monkeypatch.setenv("DEOSHOP_DATA_DIR", str(d))
    yield d


@pytest.fixture()
def client(fresh_data_dir):
    from fastapi.testclient import TestClient

    from backend.main import app

    return TestClient(app)
