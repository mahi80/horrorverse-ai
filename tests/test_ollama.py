import json
from unittest.mock import patch

import pytest

from horrorverse.ollama import OllamaError, OllamaStoryProvider


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return json.dumps(self.payload).encode()


def test_ollama_story_provider_sends_local_non_streaming_request():
    provider = OllamaStoryProvider(model="test-model")
    with patch("horrorverse.ollama.urlopen", return_value=FakeResponse(
        {"response": "FADE IN: A dark station."}
    )) as open_url:
        script = provider.generate_script("A guard hears a train at an abandoned station.", 8)
    request = open_url.call_args.args[0]
    body = json.loads(request.data)
    assert request.full_url == "http://127.0.0.1:11434/api/generate"
    assert body["model"] == "test-model"
    assert body["stream"] is False
    assert "8 minutes" in body["prompt"]
    assert script.startswith("FADE IN")


def test_ollama_rejects_invalid_input():
    provider = OllamaStoryProvider()
    with pytest.raises(ValueError):
        provider.generate_script(" ", 5)
    with pytest.raises(ValueError):
        provider.generate_script("A valid premise.", 0)


def test_ollama_reports_empty_response():
    provider = OllamaStoryProvider()
    with (
        patch("horrorverse.ollama.urlopen", return_value=FakeResponse({"response": ""})),
        pytest.raises(OllamaError, match="empty"),
    ):
        provider.generate_script("A valid premise.", 5)



def test_ollama_lists_local_models_and_checks_configured_tag():
    provider = OllamaStoryProvider(model="llama3.1:8b")
    with patch("horrorverse.ollama.urlopen", return_value=FakeResponse({
        "models": [
            {"name": "llama3.1:8b"},
            {"name": "qwen2.5:7b"},
        ]
    })) as open_url:
        assert provider.model_available()
    assert open_url.call_args.args[0].full_url.endswith("/api/tags")


def test_ollama_model_available_returns_false_for_missing_tag():
    provider = OllamaStoryProvider(model="missing:latest")
    with patch("horrorverse.ollama.urlopen", return_value=FakeResponse({
        "models": [{"name": "llama3.1:8b"}]
    })):
        assert not provider.model_available()
