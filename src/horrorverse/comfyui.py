"""ComfyUI local API client for submitting saved generation workflows."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ComfyUIError(RuntimeError):
    """Raised when the local ComfyUI server rejects or fails a request."""


class ComfyUIClient:
    """Minimal client for ComfyUI's prompt queue and history endpoints."""

    def __init__(self, base_url: str = "http://127.0.0.1:8188", timeout_seconds: int = 30):
        if timeout_seconds < 1:
            raise ValueError("timeout_seconds must be positive")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def _request(self, path: str, payload: dict | None = None) -> dict:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="GET" if data is None else "POST",
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ComfyUIError(f"ComfyUI request failed at {path}: {exc}") from exc
        if not isinstance(result, dict):
            raise ComfyUIError(f"ComfyUI returned an invalid response for {path}")
        return result

    def health(self) -> bool:
        try:
            self._request("/system_stats")
            return True
        except ComfyUIError:
            return False

    def submit_workflow(self, workflow_path: Path, client_id: str | None = None) -> str:
        workflow_path = workflow_path.expanduser().resolve()
        if not workflow_path.is_file():
            raise FileNotFoundError(workflow_path)
        try:
            workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Workflow file is not valid JSON: {workflow_path}") from exc
        if not isinstance(workflow, dict) or not workflow:
            raise ValueError("ComfyUI workflow must be a non-empty JSON object")
        payload = {"prompt": workflow}
        if client_id:
            payload["client_id"] = client_id
        result = self._request("/prompt", payload)
        prompt_id = result.get("prompt_id")
        if not isinstance(prompt_id, str) or not prompt_id:
            raise ComfyUIError("ComfyUI did not return a prompt_id")
        return prompt_id


    def submit_workflow_payload(
        self, workflow: dict, client_id: str | None = None
    ) -> str:
        """Submit an already loaded API-format workflow without writing a temp file."""
        if not isinstance(workflow, dict) or not workflow:
            raise ValueError("ComfyUI workflow must be a non-empty JSON object")
        payload = {"prompt": workflow}
        if client_id:
            payload["client_id"] = client_id
        result = self._request("/prompt", payload)
        prompt_id = result.get("prompt_id")
        if not isinstance(prompt_id, str) or not prompt_id:
            raise ComfyUIError("ComfyUI did not return a prompt_id")
        return prompt_id

    def history(self, prompt_id: str) -> dict:
        if not prompt_id or "/" in prompt_id or ".." in prompt_id:
            raise ValueError("Invalid ComfyUI prompt_id")
        return self._request(f"/history/{prompt_id}")
