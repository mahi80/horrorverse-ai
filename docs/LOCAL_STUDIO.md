# HORRORVERSE AI local studio

## Launch

Run from the repository:
- cd ~/horrorverse-ai
- source .venv/bin/activate
- uvicorn horrorverse.api:app --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000/. The dashboard is served by FastAPI and uses the local API; it does not load third-party scripts or send project data to a hosted frontend.

## Local runtime diagnostics

Use `GET /api/v1/diagnostics/local-runtime` to inspect local provider readiness before production work. It reports whether Ollama is reachable and which model tags are cached, whether ComfyUI is reachable and its configured workflow file exists, whether Piper and its configured voice files are available, and whether FFmpeg/FFprobe are on PATH. It does not return local filesystem paths, download models, run inference, or write files.

A `ready` result is only a dependency/readiness check. Prove actual Hindi generation and image/voice inference with the corresponding production workflow before treating a provider as accepted.

## First production workflow

1. Create a project with a title and premise.
2. Click **Generate grounded Hindi story locally**. This calls the configured Ollama model at OLLAMA_BASE_URL using OLLAMA_MODEL. Ollama must already be installed and the model pulled locally; the app does not download model weights.
3. Review the generated story_package asset in **Assets & review** and approve it. Story approval is required before importing generated visuals.
4. Add/generate scene images through the local ComfyUI workflow. Import them through POST /api/v1/projects/{project_id}/assets/import-comfyui; new image assets remain pending until reviewed. The dashboard previews verified image and narration assets in place so reviewers can inspect them before approval.
5. Configure Piper using PIPER_MODEL_PATH and PIPER_EXECUTABLE. The ONNX voice and matching .onnx.json config must exist locally. Click **Generate & save narration**; the track is stored as a pending-review project asset.
6. Approve the narration asset. Click **Render YouTube master**. The final master includes the approved narration track when present and can be played directly in the dashboard.
7. Click **Render vertical teaser**. The renderer uses approved pre-payoff images, burns Hindi captions and a final YouTube CTA, includes approved narration audio when present, and can be played in the dashboard.
8. Once the episode has a YouTube URL, generate platform-specific captions and CTAs in **Social campaign**.

## Important boundaries

- The dashboard is an early local workflow UI, not the complete visual screenplay/storyboard editor.
- It currently accepts a complete structured StoryPackage JSON for narration and teaser requests. Local story generation fills this automatically.
- ComfyUI checkpoint/workflow selection and image generation are still configured separately; no checkpoint or voice is downloaded by the installer.
- YouTube, Facebook and Instagram OAuth/upload adapters are not connected. The campaign preview creates post copy only; no content is published.
- Keep the API bound to loopback. Do not expose this development dashboard publicly without authentication and deployment hardening.
