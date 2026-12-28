# Web

The web component serves the prediction form and proxies selected requests to
the FastAPI service.

## Files and behavior

| File | Purpose |
|---|---|
| `index.html` | Region/operator selectors, latency/throughput inputs, and browser request/result handling. |
| `default.conf.template` | Nginx listener, static file root, and API proxy. |
| `Dockerfile` | Nginx unprivileged image. |

The form submits JSON to same-origin `POST /predict`. Nginx listens on port
`8080`, serves `/`, and proxies only `/predict`, `/health`, and `/stats`.
Proxy connect timeout is 3 seconds; read timeout is 10 seconds. `/metrics` is
not proxied.

| Variable | Default | Purpose |
|---|---|---|
| `API_UPSTREAM` | `api:8000` | Host and port used by Nginx for proxied requests. |

The container reads `API_UPSTREAM` through Nginx template substitution. There
is no frontend `.env`, package manifest, framework, or build step.

## Build, run, and verify

From the repository root:

```bash
docker network create network-insights
docker build -t network-web:local ./web
docker run --rm --network network-insights -p 8080:8080 \
  -e API_UPSTREAM=api:8000 network-web:local
```

For `api:8000` to resolve, run the web container on a Docker network with an
API container named `api`. The API must be running and able to load its model.
Open `http://localhost:8080`; verify proxy health with:

```bash
curl --fail http://localhost:8080/health
```

The GitHub workflow also runs `nginx -t` with `API_UPSTREAM=127.0.0.1:8000`.

TODO: Kubernetes workload and networking are defined, if at all, in the
external GitOps repository. CI updates its `apps/nginx/overlays/local` image.
No web deployment manifest is in this repo.

If requests fail, check API health and that `API_UPSTREAM` resolves from the
web container. HTTP `422` means the request data failed API validation.
