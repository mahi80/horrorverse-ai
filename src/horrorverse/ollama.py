"""Ollama-backed local story intelligence adapter."""
from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import ValidationError

from horrorverse.story import StoryPackage


class OllamaError(RuntimeError):
    """Raised when the local Ollama service cannot generate a story."""


def _validate_live_story_production_quality(package: StoryPackage) -> None:
    """Reject production-incomplete live drafts without tightening base schemas."""
    scene_numbers = {scene.scene_number for scene in package.scenes}
    beats_by_scene = {beat.scene_number for beat in package.fear_profile.beats}
    missing_beats = sorted(scene_numbers - beats_by_scene)
    if missing_beats:
        raise ValueError(
            "fear_profile.beats must include at least one beat for every scene; "
            f"missing scenes: {missing_beats}"
        )
    if not package.narrative_quality.suspense_beats:
        raise ValueError(
            "narrative_quality.suspense_beats must include at least one "
            "planted clue with a later payoff"
        )
    short_scenes = []
    for scene in package.scenes:
        spoken_words = len(scene.narration.split())
        minimum_words = int(scene.duration_seconds * 2)
        if spoken_words < minimum_words:
            short_scenes.append(
                f"scene {scene.scene_number}: {spoken_words}/{minimum_words} words"
            )
    if short_scenes:
        raise ValueError(
            "Narration is too sparse for scene timing; target 120-150 spoken "
            "words per minute (minimum 2 words/second): " + "; ".join(short_scenes)
        )


class OllamaStoryProvider:
    """Implements the StoryProvider contract using Ollama's local HTTP API."""

    def __init__(
        self,
        model: str = "llama3.1:8b",
        base_url: str = "http://127.0.0.1:11434",
        timeout_seconds: int = 180,
    ) -> None:
        if not model.strip():
            raise ValueError("Ollama model name cannot be empty")
        if timeout_seconds < 1:
            raise ValueError("timeout_seconds must be positive")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def generate_script(self, premise: str, target_minutes: int) -> str:
        if not premise.strip():
            raise ValueError("premise cannot be empty")
        if not 1 <= target_minutes <= 180:
            raise ValueError("target_minutes must be between 1 and 180")
        prompt = (
            "You are a professional horror screenwriter. Write an original, "
            "production-ready horror screenplay based on the premise below. "
            "Include a compelling opening, escalating dread, a coherent climax, "
            "and a satisfying ending. Use scene headings, visual action, dialogue, "
            "and narration where appropriate. Keep continuity consistent. "
            f"Target runtime: {target_minutes} minutes.\n\nPremise:\n{premise}"
        )
        payload = json.dumps(
            {"model": self.model, "prompt": prompt, "stream": False},
        ).encode("utf-8")
        request = Request(
            f"{self.base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise OllamaError(
                f"Ollama request failed at {self.base_url}; confirm Ollama is running "
                f"and model '{self.model}' is available: {exc}"
            ) from exc
        script = result.get("response")
        if not isinstance(script, str) or not script.strip():
            raise OllamaError("Ollama returned an empty or invalid response")
        return script.strip()

    def generate_story_package(
        self,
        premise: str,
        target_minutes: int,
        *,
        language: str = "hi",
    ) -> StoryPackage:
        """Generate and validate a structured, continuity-checked episode plan."""
        if not premise.strip():
            raise ValueError("premise cannot be empty")
        if not 1 <= target_minutes <= 180:
            raise ValueError("target_minutes must be between 1 and 180")
        if not language.strip():
            raise ValueError("language cannot be empty")
        schema = StoryPackage.model_json_schema()
        prompt = (
            "You are a professional horror screenwriter and production planner. "
            "Create a complete, original, grounded horror episode plan. Return "
            "only JSON matching the supplied schema. Use the requested language "
            "for story text. Make the world feel lived-in and recognizably real: "
            "choose a specific plausible location, ordinary routines, practical "
            "geography, believable work/family/social pressures and natural "
            "spoken dialogue. Use small concrete details (sounds through walls, "
            "power cuts, transport, weather, building layouts, phone habits) only "
            "when they fit the chosen place and time. Do not stereotype people "
            "or present invented folklore, news, police procedure or medical facts "
            "as verified truth. The story is fiction; never market it as a true "
            "incident unless the user supplied verifiable source material. "
            "Make characters behave rationally with incomplete information; "
            "give them understandable motives, mistakes and consequences. "
            "Build suspense through unanswered questions, fair clues, delayed "
            "confirmation, misdirection that can be explained afterward, and "
            "payoffs that reward attention. Do not explain the monster too early, "
            "use random jump scares as a substitute for tension, or resolve every "
            "mystery with coincidence. Escalate pressure scene by scene and make "
            "the climax emotionally and logically earned. Keep a suspense map: "
            "each planted viewer question must have a later payoff scene. "
            "Ensure every scene has a visual prompt, duration, sound notes, and "
            "only references characters declared in the character bible. "
            "Include realism details, human motives, consistent supernatural "
            "rules, evidence/ambiguity and a suspense_beats array in "
            "narrative_quality. Write for spoken performance: varied sentence "
            "length, subtext in dialogue, natural pauses and no repetitive "
            "AI-sounding exposition. Avoid filler scenes. "
            "Include an ordered fear_profile with carefully placed FearBeat "
            "entries: setup, reveal, visual cue, audio cue, silence-before "
            "and aftermath. Preset 5 means extreme cinematic story intensity, "
            "not unsafe playback: no strobe/flashing, no unbounded volume, "
            "and every scare requires human approval. "
            "NON-NEGOTIABLE STRUCTURE: fear_profile.beats must contain at least "
            "one valid FearBeat for EVERY scene, sorted by scene_number then "
            "offset_seconds. Each beat must fit inside its scene duration; use "
            "an offset leaving room for duration and aftermath. Never return "
            "an empty fear beats array. "
            "narrative_quality.suspense_beats must contain at least one complete "
            "SuspenseBeat with an existing setup scene and a later existing "
            "payoff scene, connected by a concrete planted clue and escalation. "
            "Never return an empty suspense_beats array. "
            "NARRATION LENGTH IS REQUIRED: write approximately 120-150 spoken "
            "words per minute in EACH scene narration. This is at least 2 words "
            "per second of scene duration (e.g. 90-112 words for 45 seconds; "
            "120-150 words for 60 seconds). Use natural, performable Hindi, "
            "varied sentences, dialogue and meaningful pauses; never pad with "
            "repetition, filler, headings or stage directions. "
            "Do not add markdown fences. "
            f"Target runtime: {target_minutes} minutes. Language: {language}. "
            f"Premise: {premise}\n\n"
            "Required keys: title, language, logline, synopsis, opening_hook, "
            "climax, ending, characters (each: name, role, description, "
            "visual_traits), scenes (each: scene_number, heading, purpose, "
            "narration, dialogue, visual_prompt, duration_seconds, sound_notes, "
            "characters), fear_profile, narrative_quality. "
            "Return a single JSON object that validates against this JSON schema:\n"
            + json.dumps(schema, ensure_ascii=False)
        )
        last_error: Exception | None = None
        for _ in range(3):
            attempt_prompt = prompt
            if last_error is not None:
                attempt_prompt += (
                    "\n\nA previous attempt was rejected with this validation error:\n"
                    f"{str(last_error)[:1500]}\n"
                    "Return the complete corrected JSON object with every required key."
                )
            payload = json.dumps(
                {
                    "model": self.model,
                    "prompt": attempt_prompt,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.7},
                },
                ensure_ascii=False,
            ).encode("utf-8")
            request = Request(
                f"{self.base_url}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=self.timeout_seconds) as response:
                    result = json.loads(response.read().decode("utf-8"))
                content = result.get("response")
                if not isinstance(content, str):
                    raise OllamaError("Ollama response field is missing")
                package = StoryPackage.model_validate_json(content)
                _validate_live_story_production_quality(package)
                return package
            except OllamaError:
                raise
            except (
                HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError,
                ValidationError, ValueError,
            ) as exc:
                if isinstance(exc, (HTTPError, URLError, TimeoutError, OSError)):
                    raise OllamaError(
                        f"Ollama could not produce a valid structured story package: {exc}"
                    ) from exc
                last_error = exc
        raise OllamaError(
            f"Ollama could not produce a valid structured story package: {last_error}"
        ) from last_error

    def translate_captions_to_english(self, source_texts: list[str]) -> list[str]:
        """Translate short Hindi subtitle lines into natural English captions."""
        if not source_texts:
            return []
        if any(not isinstance(item, str) or not item.strip() for item in source_texts):
            raise ValueError("Caption source text must contain non-empty strings")
        prompt = (
            "Translate each supplied Hindi subtitle line into concise, natural "
            "English captions for a Hindi-speaking audience that prefers English "
            "subtitles. Preserve the meaning, suspense and names. Do not add "
            "explanations, numbering or quotation marks. Use Latin-script English; "
            "transliterate names rather than writing Devanagari. Keep each line "
            "short enough to read on a vertical video. Return only JSON in the "
            "shape {\"captions\":[\"...\"]}, with exactly one translated "
            "caption for every input line and in the same order.\nINPUT:\n"
            + json.dumps(source_texts, ensure_ascii=False)
        )
        last_error: Exception | None = None
        for _ in range(2):
            payload = json.dumps(
                {
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.1},
                },
                ensure_ascii=False,
            ).encode("utf-8")
            request = Request(
                f"{self.base_url}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=self.timeout_seconds) as response:
                    result = json.loads(response.read().decode("utf-8"))
                content = result.get("response")
                if not isinstance(content, str):
                    raise OllamaError("Ollama translation response is missing")
                decoded = json.loads(content)
                captions = decoded.get("captions") if isinstance(decoded, dict) else None
                if (
                    not isinstance(captions, list)
                    or len(captions) != len(source_texts)
                    or any(not isinstance(item, str) or not item.strip() for item in captions)
                ):
                    raise ValueError("Ollama returned the wrong number of English captions")
                if any(any("\u0900" <= char <= "\u097f" for char in item) for item in captions):
                    raise ValueError("Ollama returned Devanagari instead of English captions")
                return [item.strip() for item in captions]
            except (HTTPError, URLError, TimeoutError, OSError) as exc:
                raise OllamaError(f"Ollama caption translation request failed: {exc}") from exc
            except (json.JSONDecodeError, ValueError) as exc:
                last_error = exc
                prompt += (
                    "\nThe previous response was invalid: "
                    f"{str(exc)[:500]}. Return exactly the requested JSON."
                )
        raise OllamaError(
            f"Ollama could not produce valid English captions: {last_error}"
        ) from last_error

    def list_models(self) -> list[str]:
        """Return locally installed Ollama model tags."""
        request = Request(f"{self.base_url}/api/tags", method="GET")
        try:
            with urlopen(request, timeout=min(self.timeout_seconds, 15)) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise OllamaError(f"Could not query local Ollama models: {exc}") from exc
        models = result.get("models")
        if not isinstance(models, list):
            raise OllamaError("Ollama returned an invalid model list")
        names = [item.get("name") for item in models if isinstance(item, dict)]
        return [name for name in names if isinstance(name, str)]

    def model_available(self) -> bool:
        """Check whether the configured model tag is installed locally."""
        return self.model in self.list_models()

