"""Repository layer: all SQLAlchemy queries for projects, characters and scenes."""
from datetime import UTC, datetime
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from horrorverse.models import AssetRecord, CharacterRecord, JobRecord, ProjectRecord, SceneRecord
from horrorverse.schemas import (
    CharacterCreate,
    CharacterUpdate,
    CreateProjectRequest,
    ProjectUpdate,
    RenderJobCreate,
    RenderJobUpdate,
    SceneCreate,
    SceneUpdate,
)

RecordT = TypeVar("RecordT", ProjectRecord, CharacterRecord, SceneRecord)


def _apply_changes(record: RecordT, payload: BaseModel) -> RecordT:
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(record, key, value)
    return record


def create_project(db: Session, payload: CreateProjectRequest) -> ProjectRecord:
    project = ProjectRecord(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def list_projects(db: Session) -> list[ProjectRecord]:
    return list(db.scalars(select(ProjectRecord).order_by(ProjectRecord.created_at.desc())).all())


def get_project(db: Session, project_id: int) -> ProjectRecord | None:
    return db.get(ProjectRecord, project_id)


def update_project(db: Session, project: ProjectRecord, payload: ProjectUpdate) -> ProjectRecord:
    _apply_changes(project, payload)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: ProjectRecord) -> None:
    db.delete(project)
    db.commit()


def create_character(db: Session, project_id: int, payload: CharacterCreate) -> CharacterRecord:
    character = CharacterRecord(project_id=project_id, **payload.model_dump())
    db.add(character)
    db.commit()
    db.refresh(character)
    return character


def list_characters(db: Session, project_id: int) -> list[CharacterRecord]:
    return list(
        db.scalars(
            select(CharacterRecord)
            .where(CharacterRecord.project_id == project_id)
            .order_by(CharacterRecord.id)
        ).all()
    )


def get_character(db: Session, project_id: int, character_id: int) -> CharacterRecord | None:
    return db.scalar(
        select(CharacterRecord).where(
            CharacterRecord.id == character_id,
            CharacterRecord.project_id == project_id,
        )
    )


def update_character(
    db: Session, character: CharacterRecord, payload: CharacterUpdate
) -> CharacterRecord:
    _apply_changes(character, payload)
    db.commit()
    db.refresh(character)
    return character


def delete_character(db: Session, character: CharacterRecord) -> None:
    db.delete(character)
    db.commit()


def create_scene(db: Session, project_id: int, payload: SceneCreate) -> SceneRecord:
    scene = SceneRecord(project_id=project_id, **payload.model_dump())
    db.add(scene)
    db.commit()
    db.refresh(scene)
    return scene


def list_scenes(db: Session, project_id: int) -> list[SceneRecord]:
    return list(
        db.scalars(
            select(SceneRecord)
            .where(SceneRecord.project_id == project_id)
            .order_by(SceneRecord.sequence_number)
        ).all()
    )


def get_scene(db: Session, project_id: int, scene_id: int) -> SceneRecord | None:
    return db.scalar(
        select(SceneRecord).where(
            SceneRecord.id == scene_id,
            SceneRecord.project_id == project_id,
        )
    )


def update_scene(db: Session, scene: SceneRecord, payload: SceneUpdate) -> SceneRecord:
    _apply_changes(scene, payload)
    db.commit()
    db.refresh(scene)
    return scene


def delete_scene(db: Session, scene: SceneRecord) -> None:
    db.delete(scene)
    db.commit()


def create_render_job(db: Session, project_id: int, payload: RenderJobCreate) -> JobRecord:
    job = JobRecord(project_id=project_id, job_type=payload.job_type, state="queued")
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def list_render_jobs(db: Session, project_id: int) -> list[JobRecord]:
    return list(
        db.scalars(
            select(JobRecord)
            .where(JobRecord.project_id == project_id)
            .order_by(JobRecord.id.desc())
        ).all()
    )


def get_render_job(db: Session, project_id: int, job_id: int) -> JobRecord | None:
    return db.scalar(
        select(JobRecord).where(
            JobRecord.id == job_id,
            JobRecord.project_id == project_id,
        )
    )


def update_render_job(db: Session, job: JobRecord, payload: RenderJobUpdate) -> JobRecord:
    allowed = {
        "queued": {"running", "cancelled", "failed"},
        "running": {"running", "completed", "failed", "cancelled"},
    }
    if payload.state not in allowed.get(job.state, set()):
        raise ValueError(f"Cannot transition render job from {job.state} to {payload.state}")
    if payload.state == "running" and job.started_at is None:
        job.started_at = datetime.now(UTC)
    if payload.state in {"completed", "failed", "cancelled"}:
        job.finished_at = datetime.now(UTC)
    job.state = payload.state
    job.progress_percent = (
        100 if payload.state == "completed"
        else max(job.progress_percent, payload.progress_percent)
    )
    # Keep a bounded, plain-text summary; never persist tracebacks or command secrets.
    job.error_summary = payload.error_summary if payload.state == "failed" else None
    db.commit()
    db.refresh(job)
    return job



def list_project_assets(db: Session, project_id: int) -> list[AssetRecord]:
    return list(
        db.scalars(
            select(AssetRecord)
            .where(AssetRecord.project_id == project_id)
            .order_by(AssetRecord.scene_id, AssetRecord.id.desc())
        ).all()
    )


def get_project_asset(
    db: Session, project_id: int, asset_id: int
) -> AssetRecord | None:
    return db.scalar(
        select(AssetRecord).where(
            AssetRecord.id == asset_id,
            AssetRecord.project_id == project_id,
        )
    )
