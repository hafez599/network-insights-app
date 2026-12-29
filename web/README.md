# Web

The web component serves the prediction form. It does not proxy API requests;
the Kubernetes gateway routes those straight to the FastAPI service.

## Files and behavior

| File | Purpose |
|---|---|
| `index.html` | Region/operator selectors, latency/throughput inputs, and browser request/result handling. |
| `default.conf` | Nginx listener and static file root. |
| `Dockerfile` | Nginx unprivileged image. |

The form submits JSON to same-origin `POST /predict`. The `web` HTTPRoute in
the GitOps repository (`apps/nginx/base/httproute.yaml`) sends `/predict`,
`/health`, and `/stats` to the API, and every other path to this container.
`/metrics` is not routed to the API.

There are no environment variables, frontend `.env`, package manifest,
framework, or build step.

## Build, run, and verify

From the repository root:

```bash
docker build -t network-web:local ./web
docker run --rm -p 8080:8080 network-web:local
curl --fail http://localhost:8080/
```

This serves the page only. The Predict button needs the gateway, so test it in
the cluster.

The GitHub workflow also runs `nginx -t`. CI updates the image in
`apps/nginx/overlays/local` in the GitOps repository.

If Predict returns HTTP `404` or `405`, the request reached this container
instead of the API: check the HTTPRoute. HTTP `422` means the request data
failed API validation.
