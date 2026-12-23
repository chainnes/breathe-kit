import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "breathe-test.db"
    monkeypatch.setenv("BREATHE_DB_PATH", str(db_path))
    monkeypatch.setenv("BREATHE_SEED", "0")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    from backend import db
    from backend.main import app

    db.init_db()
    with TestClient(app) as test_client:
        yield test_client
