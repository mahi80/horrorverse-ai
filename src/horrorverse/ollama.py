"""Ollama-backed local story intelligence adapter."""
from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class OllamaError(RuntimeError):
    """Raised when the local Ollama service cannot generate a story."""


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
