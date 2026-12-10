# Backend

FastAPI service and verification engine. Start from the repository root with:

```powershell
python -m pip install -e .\backend
uvicorn app.main:app --reload --app-dir backend
```

The routes are described in `shared/api_contracts.md`; every route except `GET /health` needs a Forge Invocation Token. Put local secrets in the repository-root `.env`; configuration loading is not wired yet.

