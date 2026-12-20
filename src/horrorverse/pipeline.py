"""Provider-agnostic production pipeline contracts.

Real model providers are deliberately adapters: the core pipeline must remain
usable without downloading model weights or requiring a cloud API key.
"""
from dataclasses import dataclass
from typing import Protocol


@dataclass
class GenerationContext:
    project_id: str
    prompt: str
    output_dir: str


class StoryProvider(Protocol):
    def generate_script(self, premise: str, target_minutes: int) -> str: ...


class ImageProvider(Protocol):
    def generate_image(self, prompt: str, output_path: str) -> str: ...


class VideoProvider(Protocol):
    def animate_image(self, image_path: str, prompt: str, seconds: int) -> str: ...


class AudioProvider(Protocol):
    def synthesize_speech(self, text: str, output_path: str) -> str: ...


class ProductionPipeline:
    """Coordinates provider adapters; implementations are injected by the app."""

    def __init__(self, story: StoryProvider | None = None):
        self.story = story

    def create_script(self, premise: str, target_minutes: int = 5) -> str:
        if self.story is None:
            raise RuntimeError("No story provider configured. Configure a local or hosted adapter.")
        if not 1 <= target_minutes <= 30:
            raise ValueError("target_minutes must be between 1 and 30")
        return self.story.generate_script(premise, target_minutes)
