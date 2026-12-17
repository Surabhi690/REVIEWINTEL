from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .ai import sentiment
from .config import get_settings
from .database import init_db
from .routers import admin, auth, products, profile, reviews

settings = get_settings()
init_db()
sentiment.check_backend()
settings.upload_dir.mkdir(exist_ok=True)

app = FastAPI(title="REVIEWINTEL API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","),
                   allow_methods=["*"], allow_headers=["*"])
for router in (auth.router, profile.router, products.router, reviews.router, admin.router):
    app.include_router(router)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")


@app.get("/api/health")
def health():
    return {"ok": True}
