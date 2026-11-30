"""Vercel entrypoint for ORBIT's FastAPI backend and built React frontend."""

from pathlib import Path

from fastapi.staticfiles import StaticFiles

from backend.app.main import app


frontend_dist = Path(__file__).resolve().parent / "frontend" / "dist"
if frontend_dist.is_dir():
    # Registered after API routes so /api/* continues to reach FastAPI handlers.
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
