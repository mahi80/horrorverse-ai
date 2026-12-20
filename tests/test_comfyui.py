import json
from unittest.mock import patch

import pytest

from horrorverse.comfyui import ComfyUIClient, ComfyUIError


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return json.dumps(self.payload).encode()


def test_submit_workflow_returns_prompt_id(tmp_path):
    workflow = tmp_path / "workflow.json"
    workflow.write_text('{"1":{"class_type":"SaveImage","inputs":{}}}', encoding="utf-8")
    client = ComfyUIClient()
    with patch("horrorverse.comfyui.urlopen", return_value=FakeResponse(
        {"prompt_id": "abc-123"}
    )) as open_url:
        assert client.submit_workflow(workflow, "horrorverse") == "abc-123"
    request = open_url.call_args.args[0]
    assert request.full_url.endswith("/prompt")
    assert json.loads(request.data)["prompt"]["1"]["class_type"] == "SaveImage"


def test_invalid_workflow_is_rejected(tmp_path):
    workflow = tmp_path / "bad.json"
    workflow.write_text("not json", encoding="utf-8")
    with pytest.raises(ValueError, match="valid JSON"):
        ComfyUIClient().submit_workflow(workflow)


def test_history_rejects_path_injection():
    with pytest.raises(ValueError, match="Invalid"):
        ComfyUIClient().history("../other")


def test_comfyui_health_returns_false_on_unavailable_server():
    with patch.object(ComfyUIClient, "_request", side_effect=ComfyUIError("offline")):
        assert ComfyUIClient().health() is False



def test_submit_workflow_payload_uses_comfyui_prompt_endpoint():
    client = ComfyUIClient()
    workflow = {"1": {"class_type": "SaveImage", "inputs": {}}}
    with patch.object(client, "_request", return_value={"prompt_id": "payload-1"}) as request:
        assert client.submit_workflow_payload(workflow, "test-client") == "payload-1"
    assert request.call_args.args[0] == "/prompt"
    assert request.call_args.args[1] == {
        "prompt": workflow,
        "client_id": "test-client",
    }


def test_submit_workflow_payload_rejects_empty_graph():
    with pytest.raises(ValueError, match="non-empty"):
        ComfyUIClient().submit_workflow_payload({})
