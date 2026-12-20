from fastapi import FastAPI
from horrorverse.config import settings
from horrorverse.database import check_database_connection
from horrorverse.schemas import CreateProjectRequest

app = FastAPI(title=settings.app_name, version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "horrorverse-ai"}


@app.get("/health/database")
def database_health() -> dict[str, str]:
    connected = check_database_connection()
    return {
        "status": "ok" if connected else "unavailable",
        "database": "postgresql",
    }


@app.get("/api/v1/capabilities")
def capabilities() -> dict:
    return {
        "story_pipeline": "adapter-ready",
        "image_generation": "adapter-ready",
        "image_to_video": "adapter-ready",
        "voice_and_sound": "adapter-ready",
        "publishing": {"youtube": "planned", "instagram": "planned", "facebook": "planned"},
        "note": "No social account is connected and no content is published by this starter.",
    }


@app.post("/api/v1/projects/preview")
def preview_project(request: CreateProjectRequest) -> dict:
    """Validate project intent without invoking paid or GPU model workloads."""
    return {
        "title": request.title,
        "premise": request.premise,
        "target_platforms": request.target_platforms,
        "visual_style": request.visual_style,
        "status": "draft",
    }
