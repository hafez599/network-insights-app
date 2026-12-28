# Tests

This folder tests the FastAPI endpoints without connecting to MLflow.

## Files

- `conftest.py` adds the API source path, replaces `load_model` with
  `DummyModel`, and creates a FastAPI `TestClient`.
- `test_api.py` checks health output, prediction response, invalid input, and
  process-local statistics.

The dummy model returns a drop prediction when `latency_ms > 200`; it returns
probability `0.9` for a drop and `0.1` otherwise. These tests check API
behavior, not model quality or MLflow integration.

## Run

From the repository root:

```bash
python -m pip install -r requirements-dev.txt
pytest -q
```

CI uses Python 3.13 and runs the same `pytest -q` command after installing
`requirements-dev.txt`. Ruff checks the API and tests with:

```bash
ruff check api tests
```

TODO: there are no training or web automated tests in this repository.
