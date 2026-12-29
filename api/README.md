# API

The API validates session features and serves predictions from a registered
MLflow model.

## Files and dependencies

| File | Purpose |
|---|---|
| `app/main.py` | FastAPI lifecycle, endpoints, request metrics, and prediction statistics. |
| `app/model.py` | Loads the registered model and adapts feature rows to `predict`/`predict_proba`. |
| `app/tracing.py` | Sends OpenTelemetry traces when an OTLP endpoint is set. |
| `app/schemas.py` | Pydantic input/output models. |
| `requirements.txt` | Pinned runtime dependencies. |
| `Dockerfile` | Multi-stage Python image; runs as UID `10001`. |
| `.dockerignore` | Excludes cache, env, and Docker build files. |

Pinned runtime packages: FastAPI `0.168.4`, Uvicorn `0.58.0`,
`mlflow-skinny` `3.19.0`, scikit-learn `1.10.0`, skops `0.16.0`, pandas
`3.1.2`, NumPy `2.5.5`, `prometheus-client`
`0.27.0`, OpenTelemetry SDK and OTLP HTTP exporter `1.46.2`, and the FastAPI
instrumentation `0.67b2`.

## Startup and model flow

The FastAPI lifespan function calls `load_model()` before serving. It reads
required `MODEL_VERSION`; `MODEL_NAME` defaults to `drop-predictor`. The model
wrapper loads `models:/<MODEL_NAME>/<MODEL_VERSION>` using MLflow. The API
does not train or bundle the model. A missing version or unavailable model
prevents startup.

The app does not load `.env` files. Set `MLFLOW_TRACKING_URI` in the process
environment to the registry/artifact service. The API code does not set an
explicit tracking URI default.

| Variable | Default / requirement | Use |
|---|---|---|
| `MODEL_VERSION` | Required | Registered version to load. |
| `MODEL_NAME` | `drop-predictor` | Registered model name. |
| `MLFLOW_TRACKING_URI` | Set to a reachable service | MLflow registry and artifact access. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Unset, so tracing is off | Trace receiver, such as `http://jaeger:4318`. |
| `OTEL_SERVICE_NAME` | Set with the endpoint | Service name shown in Jaeger. |
| `PATH` | `/venv/bin:$PATH` in image | Uses installed virtual-environment tools. |
| `PYTHONUNBUFFERED` | `1` in image | Unbuffered Python output. |

## Request schema and routes

`Session` fields:

- `region`: one of `cairo`, `giza`, `alexandria`, `delta`, `upper_egypt`.
- `operator`: one of `operator_a`, `operator_b`, `operator_c`.
- `latency_ms`, `throughput`: positive numbers; throughput is Mbps.

Invalid or missing request fields produce FastAPI/Pydantic HTTP `422`.

| Method and route | Success response |
|---|---|
| `GET /health` | `{"status":"ok","model_version":"<version>"}` |
| `POST /predict` | `{"drop_probability":0.0,"dropped":false,"model_version":"<version>"}` |
| `GET /stats` | `{"pod":"<hostname>","model_version":"<version>","predictions":0,"predicted_drops":0,"average_drop_probability":0.0}` |
| `GET /metrics` | Prometheus text output; hidden from OpenAPI schema. |
| `GET /docs`, `/redoc`, `/openapi.json` | FastAPI-generated documentation/schema routes. |

Prediction example:

```bash
curl -sS http://localhost:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"region":"cairo","operator":"operator_a","latency_ms":80,"throughput":20}'
```

The API returns HTTP `200` for valid endpoint calls. `/metrics` exposes
`http_requests_total` (method, matched route, status labels) and
`http_request_duration_seconds` (method and route labels; configured buckets
5 ms to 5 s). Metrics middleware excludes `/metrics`. `/stats` is in memory,
per process, and resets on restart.

There are no custom error handlers or structured logging configuration.
Uvicorn writes normal process output. Middleware records status `500` if an
endpoint raises before returning a response.

## Tracing

When `OTEL_EXPORTER_OTLP_ENDPOINT` is set, each request creates a trace. A
`/predict` trace has a `POST /predict` span and a `model.predict` child span with
the model version, probability and decision. `/health` and `/metrics` are not
traced. Tests run without an endpoint, so they send nothing.

## Run and test

From the repository root, install development dependencies and set the
registered version:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
export MODEL_VERSION=1
export MODEL_NAME=drop-predictor
export MLFLOW_TRACKING_URI=http://localhost:5000
python -m uvicorn app.main:app --app-dir api --host 0.0.0.0 --port 8000
```

Replace `1` with the version printed by training. TODO: ensure the configured
MLflow service is reachable; this repository does not start it.

Tests and lint, from the repository root:

```bash
pytest -q
ruff check api tests
```

`tests/conftest.py` replaces model loading with a dummy model, so tests do not
require MLflow. They cover health, prediction, invalid input, and stats.

## Docker and Kubernetes

```bash
docker build -t network-api:local ./api
docker run --rm -p 8000:8000 \
  -e MODEL_VERSION=1 -e MODEL_NAME=drop-predictor \
  -e MLFLOW_TRACKING_URI \
  network-api:local
```

Replace version `1`; export `MLFLOW_TRACKING_URI` to an address reachable from
the container. Do not use `localhost` for a host MLflow service from inside the
container. The image is based on `python:3.13-slim`, exposes port `8000`, and
contains API code and dependencies, not model files.

TODO: Kubernetes workload, Service, probes, Secrets, and deployment command are
not defined in this repo. CI updates the image in the external GitOps
repository path `apps/api/overlays/local`.
