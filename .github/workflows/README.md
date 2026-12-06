# CI and deployment workflows

The backend health workflow runs on pull requests into `main` and pushes to `main`. It installs the backend, starts FastAPI, and verifies that `GET /health` returns HTTP 200 and `{"status":"ok"}`.

Add the Cloud Run deployment workflow after the project, region, service account, and GitHub Actions identity provider are configured. Keep credentials out of repository files.

