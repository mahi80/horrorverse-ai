"""Repository layer: all SQLAlchemy queries for projects, characters and scenes."""
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from horrorverse.models import CharacterRecord, ProjectRecord, SceneRecord
from horrorverse.schemas import (
    CharacterCreate,
    CharacterUpdate,
    CreateProjectRequest,
    ProjectUpdate,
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
