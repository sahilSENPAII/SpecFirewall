# Backend

FastAPI service and verification engine. Start from the repository root with:

```powershell
python -m pip install -e .\backend
uvicorn app.main:app --reload --app-dir backend
```

Only `GET /health` is implemented in this scaffold. Product routes deliberately return `501` until their modules are ready. Put local secrets in the repository-root `.env`; configuration loading is not wired yet.

