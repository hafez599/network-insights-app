# Network Quality Insights

The project creates synthetic mobile network-session data, trains a binary
classifier to predict dropped sessions, and serves predictions through a
FastAPI service and a static web form. The API loads the model from an MLflow
registry. The web container uses Nginx to serve the page. In Kubernetes, the
gateway routes API calls straight to FastAPI.

## Architecture and data flow

1. `training/generate_data.py` writes session rows to `data/sessions.csv`.
2. `training/train.py` preprocesses the data, trains and evaluates a model,
   logs a run, and registers the model with MLflow.
3. The API loads `MODEL_NAME` and `MODEL_VERSION` from the MLflow registry at
   startup.
4. The browser sends session features to the gateway, which routes `/predict`
   to FastAPI. The API validates the input, calls the model, records process-local
   statistics, and returns a probability and boolean decision.
5. GitHub Actions builds API and web images and updates image references in a
   separate GitOps repository. Deployment manifests are not in this repo.

```mermaid
flowchart LR
  G["Generate synthetic data"] --> CSV["sessions.csv"] --> T["Train model"]
  T --> M["MLflow registry<br/>external service"] --> A["FastAPI"]
  B["Browser"] --> GW["Gateway, GitOps repository"]
  GW -->|/| W["Nginx web"]
  GW -->|/predict /health /stats| A
  P["Prometheus, external"] -.->|scrape /metrics| A
  CI["GitHub Actions"] --> GHCR["GHCR images"]
  CI --> GitOps["Separate GitOps repository"]
```

### Technology stack

| Area | Components and use |
|---|---|
| Frontend | HTML, CSS, browser JavaScript; Nginx serves the page. |
| Backend | Python 3.13, FastAPI, Uvicorn, Pydantic. |
| ML / MLOps | NumPy, pandas, scikit-learn, MLflow, skops. |
| Containers | Docker; separate API and web images. No Compose file. |
| CI/CD | GitHub Actions, GHCR, Kustomize commands targeting an external GitOps repo. |
| Observability | `prometheus-client` exports API metrics. No Prometheus/Grafana deployment or tracing config is included. |

Pinned packages:

| Requirements file | Packages |
|---|---|
| `api/requirements.txt` | FastAPI 0.168.4, Uvicorn 0.58.0, mlflow-skinny 3.19.0, scikit-learn 1.10.0, skops 0.16.0, pandas 3.1.2, NumPy 2.5.5, prometheus-client 0.27.0. |
| `training/requirements.txt` | MLflow 3.19.0, scikit-learn 1.10.0, pandas 3.1.2, NumPy 2.5.5. |
| `requirements-dev.txt` | API requirements plus pytest 9.0.0, httpx 0.28.1, Ruff 0.14.0. |

Python 3.13 is set in the API Dockerfile and API CI. The Nginx image uses the
mutable tag `nginxinc/nginx-unprivileged:stable-alpine`.

## Project structure

| Path | Purpose |
|---|---|
| [`.github/`](.github/README.md) | GitHub Actions workflow guide. |
| [`api/`](api/README.md) | FastAPI application and model adapter. |
| [`training/`](training/README.md) | Data generator and ML training script. |
| [`web/`](web/README.md) | Static UI, Nginx config, and image. |
| [`tests/`](tests/README.md) | API tests using a dummy model. |
| `data/sessions.csv` | Generated local data; `/data` is ignored by Git. |
| `api/app/main.py` | API lifecycle, endpoints, statistics, and HTTP metrics. |
| `api/app/model.py` | MLflow model loading and prediction adapter. |
| `api/app/schemas.py` | Request and response models. |
| `mlflow.db` | SQLite database file; no MLflow server config uses it here. |
| `requirements-dev.txt` | API dependencies plus pytest, httpx, and Ruff. |
| `.gitignore` | Ignores generated data, local env, and Python cache files. |

There are no `docker-compose` files, Kubernetes manifests, Kustomize base or
overlays, Terraform files, `.env.example`, or MLflow server configuration.
`api/.env` is ignored local state; the application does not load it.

## Prerequisites

- Python 3.13 for the API image and API CI. Training has no separate Python
  version constraint in its files.
- Docker for image build/run. The repo does not pin a Docker Engine/CLI version.
- A reachable MLflow tracking/model-registry service with artifact access to
  train and serve a real model. Its setup is a TODO; no service launcher is
  included.
- GitHub Actions, GHCR permissions, `GITOPS_TOKEN`, and Kustomize availability
  are needed only for the CI deployment-update job. Kustomize installation in
  that job is not defined; TODO: verify runner availability.

Node.js, Helm, Terraform, and a local Kubernetes cluster are not used by the
tracked project files.

## Environment variables and CI secrets

The `api/.env` file contains the names `MODEL_VERSION` and
`MLFLOW_TRACKING_URI`; its local values are not documented or loaded by code.

| Variable | Service | Default / example | Purpose |
|---|---|---|---|
| `MODEL_VERSION` | API | Required; e.g. registered version `1` | Version passed to `models:/<MODEL_NAME>/<MODEL_VERSION>`. |
| `MODEL_NAME` | API | `drop-predictor` | Registered model name. |
| `MLFLOW_TRACKING_URI` | Training / API | Training default: `http://localhost:5000`; API must reach the registry | MLflow tracking and model/artifact access. The API code does not set an explicit URI. |
| `PYTHONUNBUFFERED` | API container | `1` | Makes Python output unbuffered. |
| `PATH` | API container | `/venv/bin:$PATH` | Selects the virtual-environment executables. |
| `GITOPS_TOKEN` | GitHub Actions secret | Required by deploy job | Checks out and pushes commits to `network-insights-gitops`. |
| `GITHUB_TOKEN` | GitHub Actions secret | GitHub-provided | Authenticates image push to GHCR. |
| `GITHUB_SHA`, `GITHUB_REPOSITORY_OWNER`, `GITHUB_ACTOR` | GitHub Actions | GitHub-provided | Image tag/owner and registry login identity. |

## Quick start (full stack)

Run commands from the repository root. First install dependencies and generate
data:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt -r training/requirements.txt
python training/generate_data.py --rows 50000 --seed 42 --out data/sessions.csv
```

TODO: start or obtain an MLflow server with model registry and artifact access.
Training defaults to `http://localhost:5000`; set `MLFLOW_TRACKING_URI` if the
service uses another address. Then train:

```bash
export MLFLOW_TRACKING_URI=http://localhost:5000
python training/train.py --data data/sessions.csv --c 1.0
```

Use the printed model version below in place of `1`. For a full container
setup, `MLFLOW_TRACKING_URI` must be a URL reachable from the API container;
TODO: set this URL for the local Docker environment.

```bash
docker build -t network-api:local ./api
docker build -t network-web:local ./web
docker network create network-insights
export MODEL_VERSION=1
docker run -d --name api --network network-insights -p 8000:8000 \
  -e MODEL_VERSION="$MODEL_VERSION" -e MODEL_NAME=drop-predictor \
  -e MLFLOW_TRACKING_URI network-api:local
docker run -d --name web --network network-insights -p 8080:8080 \
  network-web:local
```

`-e MLFLOW_TRACKING_URI` passes the exported host variable into the API
container. The training example above sets `http://localhost:5000`; that URI
does not reach a host MLflow service from inside a container. Set the variable
to a container-reachable URL before starting. TODO: the repo does not define
the Docker-to-MLflow network address.
Verify the API and the page. The Predict button does not work in this setup,
because no gateway routes `/predict` from port `8080` to the API:

```bash
curl --fail http://localhost:8000/health
curl --fail http://localhost:8080/
curl --fail http://localhost:8000/metrics
curl --fail http://localhost:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"region":"cairo","operator":"operator_a","latency_ms":80,"throughput":20}'
```

Stop the containers and remove the network:

```bash
docker rm -f web api
docker network rm network-insights
```

The full stack cannot start until a compatible MLflow service and model
version are available. No one-command Compose setup exists.

## Ports and endpoints

| Service | Port | Routes / notes |
|---|---:|---|
| API | `8000` | `/health`, `/predict`, `/stats`, `/metrics`. |
| Web / Nginx | `8080` | `/` serves the form only. API paths are routed by the gateway. |
| MLflow | `5000` default URI in training code | External dependency; no MLflow service or port is defined here. |

## Common troubleshooting

| Problem | Check |
|---|---|
| API startup fails | `MODEL_VERSION` is required. Confirm the model version, MLflow URI, and artifact access. |
| Training cannot connect | Training defaults to `http://localhost:5000`; provide a running MLflow service and set `MLFLOW_TRACKING_URI`. |
| Predict returns HTTP 404 or 405 | The request reached the web container. Open the app through the gateway and check the `web` HTTPRoute in the GitOps repo. |
| Prediction returns HTTP 422 | Use supported region/operator values and positive latency/throughput. |
| Workflow update cannot push | Verify `GITOPS_TOKEN` access to the expected same-owner GitOps repository. |
| Workflow does not run on workflow-file edit | Path filters mention `.yml`, but workflow files are named `.yaml`. |

## Tests and component guides

Run API tests and lint from the repository root:

```bash
pytest -q
ruff check api tests
```

See [training](training/README.md), [API](api/README.md), [web](web/README.md),
[tests](tests/README.md), and [CI workflows](.github/README.md) for details.
