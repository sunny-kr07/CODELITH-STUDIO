from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.routes import router


app = FastAPI(title="CODELITH STUDIO API", version="1.0.0")
allowed_origins = [settings.frontend_url, "http://localhost:4173"]
allowed_origins.extend(
    origin.strip()
    for origin in settings.frontend_urls.split(",")
    if origin.strip()
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(allowed_origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
