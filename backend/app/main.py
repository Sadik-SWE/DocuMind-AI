
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes import health
from app.api.routes import health, documents


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "AI-powered financial document intelligence system "
        "for document processing, invoice extraction, "
        "validation and intelligent search."
    ),
    debug=settings.DEBUG,
)

# CORS Configuration
origins = [
    origin.strip()
    for origin in settings.ALLOWED_ORIGINS.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routes
app.include_router(
    documents.router,
    prefix=f"{settings.API_V1_PREFIX}/documents",
    tags=["Documents"]
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to DocuMind AI API",
        "documentation": "/docs",
        "status": "running"
    }
