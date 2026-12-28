# GitHub Actions

This folder contains separate API and web workflows. Both target `main` and
use path filters for pushes and pull requests.

## Workflows

| Workflow | Checks and image |
|---|---|
| `workflows/api.yaml` | Gitleaks, Hadolint, Python 3.13, dependency install, Ruff, pytest; builds `network-api`. |
| `workflows/web.yaml` | Gitleaks, Hadolint; builds `network-web` and checks Nginx config with `nginx -t`. |

The checked tool versions include Gitleaks `v8.30.1`, Hadolint Action
`v3.5.0`, Trivy Action `v0.36.0`, and Python `3.13`. GitHub Actions are pinned
to versions/commit hashes in the workflow files.

Both workflows scan images with Trivy for HIGH/CRITICAL issues, with
`ignore-unfixed: true` and `exit-code: "0"`. On push events, they log in to
GHCR and push `ghcr.io/<lowercase-owner>/network-api:<commit-sha>` or
`ghcr.io/<lowercase-owner>/network-web:<commit-sha>`.

The deploy job checks out
`${GITHUB_REPOSITORY_OWNER}/network-insights-gitops` with `GITOPS_TOKEN`.
It runs `kustomize edit set image` in
`apps/api/overlays/local` or `apps/nginx/overlays/local`, commits the image
update, then retries `git pull --rebase` and `git push` up to three times.

## Variables, secrets, and limits

- `GITHUB_TOKEN` is used for GHCR login.
- `GITOPS_TOKEN` must allow checkout and push to the GitOps repository.
- `GITHUB_REPOSITORY_OWNER` sets the lowercase image namespace;
  `GITHUB_SHA` is the image tag; `GITHUB_ACTOR` is the registry username.
- API check dependencies come from `requirements-dev.txt`; Python is set to
  `3.13`.

The workflows do not train models, publish a training image, set
`MODEL_VERSION`, or define cluster resources or Argo CD. Kustomize is invoked
but not installed by an explicit workflow step; TODO: verify it is available
on the runner.

The workflows are named `.yaml`, but path filters refer to
`.github/workflows/api.yml` and `web.yml`. A change only to a workflow file may
not match its path filter. Training files are not in the workflow filters.
