# ComfyUI local generation backend

Horrorverse includes a small client for a locally running ComfyUI instance.
It submits an exported API-format workflow JSON to `POST /prompt`, returns
the queue's prompt ID, and can retrieve its history. The client does not install
ComfyUI, download checkpoints, or assume a particular custom-node set.

## Start and connect

Run ComfyUI separately on the local workstation, normally at
`http://127.0.0.1:8188`. Export workflows using ComfyUI's API format and keep
workflow files and generated media under the ignored local output/model folders.

```python
from pathlib import Path
from horrorverse.comfyui import ComfyUIClient

comfy = ComfyUIClient()
if not comfy.health():
    raise RuntimeError("Start ComfyUI before submitting a workflow")
prompt_id = comfy.submit_workflow(Path("workflows/image_api.json"))
print(comfy.history(prompt_id))
```

Wan 2.1 13B and AnimateDiff require separate compatible workflow graphs,
checkpoints, VAE/text encoders, and potentially custom nodes. Keep those
workflow JSON files and model weights outside Git until their licenses and
exact node/model compatibility are reviewed. Do not assume the 13B video model
fits a 12 GB GPU without a tested quantization/offload configuration. The
initial integration deliberately submits workflows generically rather than
pretending one universal Wan/AnimateDiff graph works on every ComfyUI setup.
