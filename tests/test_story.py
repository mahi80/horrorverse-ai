import json
from unittest.mock import patch

import pytest

from horrorverse.ollama import OllamaError, OllamaStoryProvider
from horrorverse.story import StoryPackage


def _valid_package():
    return {
        "title": "The Last Train",
        "language": "hi",
        "logline": "एक बंद स्टेशन पर रात का पहरेदार एक ऐसी ट्रेन सुनता है जो मौजूद नहीं है।",
        "synopsis": "एक सुनसान स्टेशन पर पहरेदार को हर रात ट्रेन की आवाज़ सुनाई देती है। वह जांच करता है और पुराने रिकॉर्ड में अपना ही नाम पाता है।",
        "opening_hook": "घड़ी रात के बारह बजाती है, जबकि स्टेशन की बिजली बंद है।",
        "climax": "पहरेदार ट्रेन के डिब्बे में अपने भविष्य का दृश्य देखता है।",
        "ending": "सुबह स्टेशन खाली है, लेकिन लॉगबुक में अगली रात की ड्यूटी दर्ज है।",
        "characters": [{
            "name": "Ravi", "role": "guard", "description": "एक सतर्क रात का पहरेदार।",
            "visual_traits": ["नीली वर्दी", "थकी आंखें"],
        }],
        "fear_profile": {"preset": 5, "name": "extreme_cinematic", "beats": [{
            "scene_number": 1, "offset_seconds": 15, "fear_type": "sudden_reveal",
            "intensity": 5, "setup": "रवि को दरवाज़े के पीछे से सांस सुनाई देती है।",
            "visual_event": "दरवाज़े के पीछे एक परछाईं दिखाई देती है।",
            "visual_cue": "shadow_reveal", "audio_cue": "cinematic_low_impact",
        }]},
        "scenes": [{
            "scene_number": 1, "heading": "EXT. STATION - NIGHT",
            "purpose": "रहस्य का परिचय", "narration": "स्टेशन पर हवा अचानक थम जाती है।",
            "dialogue": [], "visual_prompt": "एक खाली भारतीय रेलवे स्टेशन, सिनेमाई डरावना वातावरण।",
            "duration_seconds": 60, "sound_notes": "दूर से आती ट्रेन की सीटी",
            "characters": ["Ravi"],
        }],
    }


def _live_valid_package():
    payload = _valid_package()
    payload["scenes"][0]["duration_seconds"] = 60
    payload["scenes"][0]["narration"] = " ".join(["रवि स्टेशन की हर आवाज़ ध्यान से सुनता है।"] * 24)
    payload["scenes"].append({
        "scene_number": 2,
        "heading": "INT. SIGNAL ROOM - NIGHT",
        "purpose": "The planted clue is explained.",
        "narration": " ".join(["लॉगबुक में दर्ज निशान का अर्थ अब साफ़ होता है।"] * 24),
        "dialogue": [],
        "visual_prompt": "एक पुराना सिग्नल कमरा।",
        "duration_seconds": 60,
        "sound_notes": "दूर की घंटी",
        "characters": ["Ravi"],
    })
    payload["fear_profile"]["beats"].append({
        "scene_number": 2, "offset_seconds": 15, "fear_type": "psychological",
        "intensity": 3, "setup": "कमरे में किसी के चलने की आवाज़ आती है।",
        "visual_event": "धूल पर नए पैरों के निशान उभरते हैं।",
        "visual_cue": "hold_on_empty_frame", "audio_cue": "low_room_tone",
    })
    payload["narrative_quality"] = {
        "suspense_beats": [{
            "scene_number": 1,
            "viewer_question": "बंद स्टेशन पर ट्रेन की आवाज़ कौन कर रहा है?",
            "planted_clue": "लॉगबुक में रवि के हस्ताक्षर पहले से मौजूद हैं।",
            "escalation": "हर रात हस्ताक्षर का समय बदलता है।",
            "payoff_scene": 2,
            "payoff": "रवि समझता है कि हस्ताक्षर अगली रात से आए हैं।",
            "reveal_strength": 3,
        }]
    }
    return payload


def test_story_package_validates_sequential_scenes_and_character_references():
    package = StoryPackage.model_validate(_valid_package())
    assert package.scenes[0].scene_number == 1
    assert package.language == "hi"
    assert package.fear_profile.preset == 5
    assert package.fear_profile.beats[0].intensity == 5


def test_story_package_rejects_unknown_character_reference():
    payload = _valid_package()
    payload["scenes"][0]["characters"] = ["Unknown"]
    with pytest.raises(ValueError, match="unknown characters"):
        StoryPackage.model_validate(payload)


def test_ollama_generates_structured_hindi_story_package():
    response = {"response": json.dumps(_live_valid_package(), ensure_ascii=False)}
    provider = OllamaStoryProvider(model="test-model")
    with patch("horrorverse.ollama.urlopen", return_value=type(
        "Response", (), {
            "__enter__": lambda self: self,
            "__exit__": lambda self, *args: None,
            "read": lambda self: json.dumps(response, ensure_ascii=False).encode("utf-8"),
        }
    )()):
        package = provider.generate_story_package(
            "A guard hears a train at a closed station.", 5, language="hi"
        )
    assert package.title == "The Last Train"
    assert package.scenes[0].characters == ["Ravi"]


def test_ollama_retries_story_with_missing_beats_or_sparse_narration():
    response = {"response": json.dumps(_valid_package(), ensure_ascii=False)}
    provider = OllamaStoryProvider(model="test-model")
    with patch("horrorverse.ollama.urlopen", return_value=type(
        "Response", (), {
            "__enter__": lambda self: self,
            "__exit__": lambda self, *args: None,
            "read": lambda self: json.dumps(response, ensure_ascii=False).encode("utf-8"),
        }
    )()), pytest.raises(OllamaError, match="missing scenes|Narration is too sparse|suspense_beats must include"):
        provider.generate_story_package(
            "A guard hears a train at a closed station.", 5, language="hi"
        )


def test_ollama_translates_hindi_captions_to_english():
    translated = ["The station suddenly falls silent.", "A shadow moves behind the door."]
    response = {"response": json.dumps({"captions": translated}, ensure_ascii=False)}
    provider = OllamaStoryProvider(model="test-model")
    with patch("horrorverse.ollama.urlopen", return_value=type(
        "Response", (), {
            "__enter__": lambda self: self,
            "__exit__": lambda self, *args: None,
            "read": lambda self: json.dumps(response, ensure_ascii=False).encode("utf-8"),
        }
    )()):
        result = provider.translate_captions_to_english([
            "स्टेशन पर हवा अचानक थम जाती है।",
            "दरवाज़े के पीछे एक परछाईं हिलती है।",
        ])
    assert result == translated
    assert all(not any("\u0900" <= char <= "\u097f" for char in line) for line in result)


def test_ollama_rejects_devanagari_caption_translation():
    response = {"response": json.dumps({"captions": ["दरवाज़ा खुला।"]}, ensure_ascii=False)}
    provider = OllamaStoryProvider(model="test-model")
    with patch("horrorverse.ollama.urlopen", return_value=type(
        "Response", (), {
            "__enter__": lambda self: self,
            "__exit__": lambda self, *args: None,
            "read": lambda self: json.dumps(response, ensure_ascii=False).encode("utf-8"),
        }
    )()), pytest.raises(OllamaError, match="English captions"):
        provider.translate_captions_to_english(["The door opened."])


def test_ollama_rejects_invalid_structured_json():
    provider = OllamaStoryProvider(model="test-model")
    with patch("horrorverse.ollama.urlopen", return_value=type(
        "Response", (), {
            "__enter__": lambda self: self,
            "__exit__": lambda self, *args: None,
            "read": lambda self: b'{"response":"not-json"}',
        }
    )()), pytest.raises(OllamaError, match="structured story"):
        provider.generate_story_package("A valid premise.", 5)
