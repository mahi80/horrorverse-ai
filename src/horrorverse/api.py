from fastapi import Depends, FastAPI, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from horrorverse.config import settings
from horrorverse.database import check_database_connection, get_db
from horrorverse.models import CharacterRecord, ProjectRecord, SceneRecord
from horrorverse.schemas import (
    CharacterCreate,
    CharacterRead,
    CharacterUpdate,
    CreateProjectRequest,
    ProjectRead,
    ProjectUpdate,
    SceneCreate,
    SceneRead,
    SceneUpdate,
)

app = FastAPI(title=settings.app_name, version="0.2.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "horrorverse-ai"}


@app.get("/health/database")
def database_health() -> dict[str, str]:
    connected = check_database_connection()
    return {"status": "ok" if connected else "unavailable", "database": "postgresql"}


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


@app.post("/api/v1/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(payload: CreateProjectRequest, db: Session = Depends(get_db)):
    project = ProjectRecord(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@app.get("/api/v1/projects", response_model=list[ProjectRead])
def list_projects(db: Session = Depends(get_db)):
    return db.scalars(select(ProjectRecord).order_by(ProjectRecord.created_at.desc())).all()


@app.get("/api/v1/projects/{project_id}", response_model=ProjectRead)
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = db.get(ProjectRecord, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@app.patch("/api/v1/projects/{project_id}", response_model=ProjectRead)
def update_project(project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db)):
    project = db.get(ProjectRecord, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return project


@app.delete("/api/v1/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: Session = Depends(get_db)):
    project = db.get(ProjectRecord, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(project)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/api/v1/projects/{project_id}/characters", response_model=CharacterRead, status_code=status.HTTP_201_CREATED)
def create_character(project_id: int, payload: CharacterCreate, db: Session = Depends(get_db)):
    if db.get(ProjectRecord, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    character = CharacterRecord(project_id=project_id, **payload.model_dump())
    db.add(character)
    db.commit()
    db.refresh(character)
    return character


@app.get("/api/v1/projects/{project_id}/characters", response_model=list[CharacterRead])
def list_characters(project_id: int, db: Session = Depends(get_db)):
    if db.get(ProjectRecord, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return db.scalars(
        select(CharacterRecord).where(CharacterRecord.project_id == project_id).order_by(CharacterRecord.id)
    ).all()


@app.post("/api/v1/projects/{project_id}/scenes", response_model=SceneRead, status_code=status.HTTP_201_CREATED)
def create_scene(project_id: int, payload: SceneCreate, db: Session = Depends(get_db)):
    if db.get(ProjectRecord, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    scene = SceneRecord(project_id=project_id, **payload.model_dump())
    db.add(scene)
    db.commit()
    db.refresh(scene)
    return scene


@app.get("/api/v1/projects/{project_id}/scenes", response_model=list[SceneRead])
def list_scenes(project_id: int, db: Session = Depends(get_db)):
    if db.get(ProjectRecord, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return db.scalars(
        select(SceneRecord).where(SceneRecord.project_id == project_id).order_by(SceneRecord.sequence_number)
    ).all()



@app.patch("/api/v1/projects/{project_id}/characters/{character_id}", response_model=CharacterRead)
def update_character(project_id: int, character_id: int, payload: CharacterUpdate, db: Session = Depends(get_db)):
    character = db.scalar(
        select(CharacterRecord).where(
            CharacterRecord.id == character_id,
            CharacterRecord.project_id == project_id,
        )
    )
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(character, key, value)
    db.commit()
    db.refresh(character)
    return character


@app.delete("/api/v1/projects/{project_id}/characters/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_character(project_id: int, character_id: int, db: Session = Depends(get_db)):
    character = db.scalar(
        select(CharacterRecord).where(
            CharacterRecord.id == character_id,
            CharacterRecord.project_id == project_id,
        )
    )
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found")
    db.delete(character)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.patch("/api/v1/projects/{project_id}/scenes/{scene_id}", response_model=SceneRead)
def update_scene(project_id: int, scene_id: int, payload: SceneUpdate, db: Session = Depends(get_db)):
    scene = db.scalar(
        select(SceneRecord).where(
            SceneRecord.id == scene_id,
            SceneRecord.project_id == project_id,
        )
    )
    if scene is None:
        raise HTTPException(status_code=404, detail="Scene not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(scene, key, value)
    db.commit()
    db.refresh(scene)
    return scene


@app.delete("/api/v1/projects/{project_id}/scenes/{scene_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scene(project_id: int, scene_id: int, db: Session = Depends(get_db)):
    scene = db.scalar(
        select(SceneRecord).where(
            SceneRecord.id == scene_id,
            SceneRecord.project_id == project_id,
        )
    )
    if scene is None:
        raise HTTPException(status_code=404, detail="Scene not found")
    db.delete(scene)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
