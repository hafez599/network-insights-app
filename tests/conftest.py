import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

from app import main  # noqa: E402


class DummyModel:
    """Stands in for the MLflow model, which CI cannot reach."""

    version = "test"

    def predict(self, features: dict) -> tuple[float, bool]:
        dropped = features["latency_ms"] > 200
        return (0.9 if dropped else 0.1), dropped


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "load_model", DummyModel)
    with TestClient(main.app) as test_client:
        yield test_client