import hashlib

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from test_story import _valid_package

from horrorverse.asset_pipeline import review_asset
from horrorverse.models import AssetRecord, Base, ProjectRecord, SceneRecord
from horrorverse.social_teaser import (
    build_social_teaser_timeline,
    render_social_teaser,
    write_social_teaser_captions,
)
from horrorverse.story import StoryPackage


@pytest.fixture()
def teaser_db(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        project = ProjectRecord(title="Teaser", premise="A late-night railway mystery.")
        session.add(project)
        session.commit()
        scenes = []
        for number in range(1, 4):
            scene = SceneRecord(
                project_id=project.id,
                sequence_number=number,
                duration_seconds=12,
                visual_prompt=f"Scene {number}",
            )
            session.add(scene)
            session.flush()
            media = tmp_path / f"scene-{number}.png"
            media.write_bytes(f"frame-{number}".encode())
            asset = AssetRecord(
                project_id=project.id,
                scene_id=scene.id,
                asset_type="fear_frame",
                relative_path=f"projects/{project.id}/assets/{media.name}",
                checksum=hashlib.sha256(media.read_bytes()).hexdigest(),
                metadata_json={"review_status": "pending"},
            )
            session.add(asset)
            scenes.append((scene, asset, media))
        session.commit()
        for scene, asset, media in scenes:
            destination = tmp_path / asset.relative_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(media.read_bytes())
            review_asset(session, asset, approved=True, reviewer="Director")
        yield session, project.id, tmp_path
    engine.dispose()


def _story():
    payload = _valid_package()
    payload["scenes"].append({
        "scene_number": 2,
        "heading": "INT. SIGNAL ROOM - NIGHT",
        "purpose": "A clue appears in the records.",
        "narration": "लॉगबुक में रवि की लिखावट आज की तारीख से पहले मिलती है।",
        "dialogue": [],
        "visual_prompt": "धूल भरा रेलवे सिग्नल रूम।",
        "duration_seconds": 12,
        "sound_notes": "",
        "characters": ["Ravi"],
    })
    payload["scenes"].append({
        "scene_number": 3,
        "heading": "INT. PLATFORM - NIGHT",
        "purpose": "The mystery is resolved.",
        "narration": "रवि को जवाब मिल जाता है।",
        "dialogue": [],
        "visual_prompt": "खाली प्लेटफॉर्म।",
        "duration_seconds": 12,
        "sound_notes": "",
        "characters": ["Ravi"],
    })
    payload["narrative_quality"] = {
        "suspense_beats": [{
            "scene_number": 1,
            "viewer_question": "बंद स्टेशन पर ट्रेन की आवाज़ कौन कर रहा है?",
            "planted_clue": "लॉगबुक में हस्ताक्षर पहले से मौजूद हैं।",
            "escalation": "सिग्नल अपने आप हरा हो जाता है।",
            "payoff_scene": 3,
            "payoff": "रवि को अपनी ही लिखावट में जवाब मिलता है।",
            "reveal_strength": 3,
        }]
    }
    return StoryPackage.model_validate(payload)


def test_teaser_timeline_excludes_payoff_and_caps_duration(teaser_db):
    session, project_id, root = teaser_db
    timeline = build_social_teaser_timeline(
        session,
        project_id=project_id,
        asset_root=root,
        story=_story(),
        max_duration_seconds=15,
    )
    assert len(timeline) == 2
    assert [item.duration_seconds for item in timeline] == [12, 3]
    assert all("scene-3" not in item.media_path.name for item in timeline)


def test_long_opening_scene_cannot_consume_entire_teaser_budget(teaser_db):
    session, project_id, root = teaser_db
    rows = session.query(SceneRecord).filter_by(project_id=project_id).order_by(
        SceneRecord.sequence_number
    ).all()
    rows[0].duration_seconds = 60
    rows[1].duration_seconds = 45
    rows[2].duration_seconds = 45
    fourth = SceneRecord(
        project_id=project_id,
        sequence_number=4,
        duration_seconds=60,
        visual_prompt="Final reveal",
    )
    session.add(fourth)
    session.flush()
    media = root / "scene-4.png"
    media.write_bytes(b"frame-4")
    asset = AssetRecord(
        project_id=project_id,
        scene_id=fourth.id,
        asset_type="fear_frame",
        relative_path=f"projects/{project_id}/assets/{media.name}",
        checksum=hashlib.sha256(media.read_bytes()).hexdigest(),
        metadata_json={"review_status": "pending"},
    )
    session.add(asset)
    session.commit()
    destination = root / asset.relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(media.read_bytes())
    review_asset(session, asset, approved=True, reviewer="Director")

    payload = _story().model_dump()
    payload["scenes"].append({
        "scene_number": 4,
        "heading": "INT. PLATFORM - DAWN",
        "purpose": "The final revelation.",
        "narration": "रहस्य का अंतिम उत्तर मिलता है।",
        "dialogue": [],
        "visual_prompt": "सुबह का खाली प्लेटफॉर्म।",
        "duration_seconds": 60,
        "sound_notes": "",
        "characters": ["Ravi"],
    })
    payload["narrative_quality"]["suspense_beats"][0]["payoff_scene"] = 4
    payload["narrative_quality"]["suspense_beats"][0]["payoff"] = (
        "रवि समझता है कि आवाज़ भविष्य से आई थी।"
    )
    story = StoryPackage.model_validate(payload)
    timeline = build_social_teaser_timeline(
        session,
        project_id=project_id,
        asset_root=root,
        story=story,
        max_duration_seconds=30,
    )
    assert len(timeline) >= 2
    assert sum(item.duration_seconds for item in timeline) <= 30
    assert all("scene-4" not in item.media_path.name for item in timeline)

    captions = write_social_teaser_captions(
        session,
        project_id=project_id,
        asset_root=root,
        output_path=root / "long-opening.srt",
        story=story,
        max_duration_seconds=30,
        caption_translator=lambda texts: [
            "A clue is revealed." for _ in texts
        ],
    )
    caption_text = captions.read_text(encoding="utf-8")
    assert "00:00:30,000" in caption_text
    assert "रहस्य का अंतिम उत्तर" not in caption_text


def test_teaser_requires_approved_pre_payoff_frames(teaser_db):
    session, project_id, root = teaser_db
    scene = session.query(SceneRecord).filter_by(project_id=project_id, sequence_number=2).one()
    asset = session.query(AssetRecord).filter_by(scene_id=scene.id).one()
    asset.metadata_json = {"review_status": "rejected"}
    session.commit()
    with pytest.raises(ValueError, match="no approved fear frame"):
        build_social_teaser_timeline(
            session, project_id=project_id, asset_root=root, story=_story()
        )


def test_teaser_rejects_modified_approved_frame(teaser_db):
    session, project_id, root = teaser_db
    scene = session.query(SceneRecord).filter_by(project_id=project_id, sequence_number=1).one()
    asset = session.query(AssetRecord).filter_by(scene_id=scene.id).one()
    (root / asset.relative_path).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="checksum mismatch"):
        build_social_teaser_timeline(
            session, project_id=project_id, asset_root=root, story=_story()
        )



def test_teaser_captions_are_english_and_follow_approved_scene_timing(teaser_db):
    session, project_id, root = teaser_db
    translated = [
        "The air suddenly falls still at the station.",
        "The clue appears in the old logbook.",
    ]
    captions = write_social_teaser_captions(
        session,
        project_id=project_id,
        asset_root=root,
        output_path=root / "teaser-en.srt",
        story=_story(),
        max_duration_seconds=30,
        caption_translator=lambda texts: translated,
    )
    text = captions.read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:12,000" in text
    assert "00:00:12,000 --> 00:00:21,000" in text
    assert "The air suddenly falls still at the station." in text
    assert "The clue appears in the old logbook." in text
    assert "Watch the full story on YouTube" in text
    assert not any("\u0900" <= char <= "\u097f" for char in text)



def test_social_teaser_refuses_unapproved_narration_track(teaser_db):
    session, project_id, root = teaser_db
    narration = root / "narration.m4a"
    narration.write_bytes(b"narration")
    session.add(AssetRecord(
        project_id=project_id,
        scene_id=None,
        asset_type="narration_track",
        relative_path="narration.m4a",
        checksum="not-used-before-approval",
        metadata_json={"review_status": "pending"},
    ))
    session.commit()
    with pytest.raises(ValueError, match="none has been approved"):
        render_social_teaser(
            session,
            project_id=project_id,
            asset_root=root,
            output_path=root / "teaser.mp4",
            story=_story(),
        )
