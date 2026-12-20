import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from horrorverse.comfyui import ComfyUIClient
from horrorverse.fear_engine import FearBeat, FearType, VisualCue
from horrorverse.fear_visuals import (
    NEGATIVE_TOKEN,
    POSITIVE_TOKEN,
    SEED_TOKEN,
    FearVisualError,
    FearVisualGenerator,
    build_fear_visual_prompt,
    default_scene_visual_beat,
    prepare_fear_workflow,
)
from horrorverse.story import StoryCharacter, StoryScene


def _inputs():
    beat = FearBeat(
        scene_number=1,
        offset_seconds=12,
        fear_type=FearType.SUDDEN_REVEAL,
        intensity=5,
        setup="The guard hears a second set of footsteps.",
        visual_event="A dark silhouette stands behind the guard.",
        visual_cue=VisualCue.SHADOW_REVEAL,
        audio_cue="low_cinematic_hit",
    )
    scene = StoryScene(
        scene_number=1,
        heading="INT. CLOSED STATION - NIGHT",
        purpose="Reveal the unseen presence.",
        narration="रवि पीछे मुड़ता है।",
        visual_prompt="An abandoned Indian railway platform under a dim lamp.",
        duration_seconds=45,
        characters=["Ravi"],
    )
    character = StoryCharacter(
        name="Ravi",
        role="night guard",
        description="A tired railway guard in a navy uniform.",
        visual_traits=["navy uniform", "small scar over left eyebrow"],
    )
    return beat, scene, [character]


def test_fear_visual_prompt_uses_story_event_and_character_continuity():
    beat, scene, characters = _inputs()
    prompt = build_fear_visual_prompt(beat, scene, characters)
    assert beat.visual_event in prompt
    assert "small scar over left eyebrow" in prompt
    assert "silhouette emerging from deep shadow" in prompt
    assert "no captions" in prompt


def test_prepare_workflow_replaces_tokens_without_mutating_template():
    template = {
        "1": {"class_type": "CLIPTextEncode", "inputs": {"text": POSITIVE_TOKEN}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": NEGATIVE_TOKEN}},
        "3": {"class_type": "KSampler", "inputs": {"seed": SEED_TOKEN}},
    }
    prepared = prepare_fear_workflow(template, "cinematic silhouette", seed=42)
    assert prepared["1"]["inputs"]["text"] == "cinematic silhouette"
    assert "watermark" in prepared["2"]["inputs"]["text"]
    assert prepared["3"]["inputs"]["seed"] == 42
    assert template["1"]["inputs"]["text"] == POSITIVE_TOKEN


def test_prepare_workflow_requires_positive_prompt_token():
    with pytest.raises(FearVisualError, match="must contain"):
        prepare_fear_workflow({"1": {"inputs": {"text": "fixed prompt"}}}, "new prompt")


def test_generator_submits_prompt_patched_workflow(tmp_path):
    beat, scene, characters = _inputs()
    workflow_path = tmp_path / "fear-api.json"
    workflow_path.write_text(json.dumps({
        "1": {"class_type": "CLIPTextEncode", "inputs": {"text": POSITIVE_TOKEN}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": NEGATIVE_TOKEN}},
        "3": {"class_type": "KSampler", "inputs": {"seed": SEED_TOKEN}},
    }), encoding="utf-8")
    client = Mock(spec=ComfyUIClient)
    client.submit_workflow_payload.return_value = "queue-123"
    generator = FearVisualGenerator(client)
    prompt_id = generator.submit(
        workflow_path, beat, scene, characters, seed=1234
    )
    assert prompt_id == "queue-123"
    workflow = client.submit_workflow_payload.call_args.args[0]
    assert beat.visual_event in workflow["1"]["inputs"]["text"]
    assert workflow["3"]["inputs"]["seed"] == 1234


def test_generator_result_extracts_comfyui_image_references():
    client = Mock(spec=ComfyUIClient)
    client.history.return_value = {
        "queue-123": {
            "outputs": {
                "9": {
                    "images": [{
                        "filename": "fear_00001.png",
                        "subfolder": "horrorverse",
                        "type": "output",
                    }]
                }
            }
        }
    }
    result = FearVisualGenerator(client).result("queue-123")
    assert result["images"] == [{
        "filename": "fear_00001.png",
        "subfolder": "horrorverse",
        "type": "output",
    }]



def test_default_scene_visual_beat_uses_restrained_psychological_direction():
    _, scene, _ = _inputs()
    beat = default_scene_visual_beat(scene)
    assert beat.scene_number == scene.scene_number
    assert beat.fear_type == FearType.PSYCHOLOGICAL
    assert beat.intensity == 3
    assert beat.visual_cue == VisualCue.HOLD_ON_EMPTY_FRAME
    assert beat.requires_human_approval is True



def test_included_sdxl_workflow_template_has_all_required_tokens():
    workflow_path = Path("config/comfyui/sdxl_api_workflow.template.json")
    workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
    prepared = prepare_fear_workflow(
        workflow,
        "An empty railway platform at midnight.",
        negative_prompt="text, watermark",
        seed=12345,
    )
    assert prepared["2"]["inputs"]["text"] == "An empty railway platform at midnight."
    assert prepared["3"]["inputs"]["text"] == "text, watermark"
    assert prepared["5"]["inputs"]["seed"] == 12345
