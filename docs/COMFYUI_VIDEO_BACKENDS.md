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


## Fear Engine visual generation

`horrorverse.fear_visuals.FearVisualGenerator` converts an approved
`FearBeat` plus its `StoryScene` and character bible into a continuity-aware
image prompt, fills an exported ComfyUI API workflow, and queues it locally.
This is an image-frame integration; it does not yet animate the frame into
video or select/download a checkpoint.

Prepare an API-format workflow JSON outside Git. In the positive CLIP text
encoder input, use `{{HORRORVERSE_POSITIVE_PROMPT}}`; in the negative encoder,
use `{{HORRORVERSE_NEGATIVE_PROMPT}}`; in the sampler seed input, optionally
use `{{HORRORVERSE_SEED}}`. The adapter replaces only these explicit
placeholders and refuses to submit a graph without the positive prompt token.
Keep model-specific node IDs and workflow details in your local workflow file.

```python
from pathlib import Path
from horrorverse.comfyui import ComfyUIClient
from horrorverse.fear_visuals import FearVisualGenerator
from horrorverse.fear_engine import FearBeat, FearType, VisualCue
from horrorverse.story import StoryCharacter, StoryScene

beat = FearBeat(
    scene_number=1,
    offset_seconds=22,
    fear_type=FearType.SUDDEN_REVEAL,
    intensity=5,
    setup="The guard hears a second set of footsteps.",
    visual_event="A silhouette stands behind the guard.",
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
generator = FearVisualGenerator(ComfyUIClient())
prompt_id = generator.submit(
    Path("workflows/fear_still_api.json"),
    beat,
    scene,
    [character],
    seed=42005,
)
# Poll through generator.result(prompt_id) after ComfyUI has finished.
```

The result contains ComfyUI output file references (filename, subfolder and
type). It deliberately does not expose arbitrary filesystem paths or download
files automatically. A later asset-ingestion step must copy approved images
into the project's managed media directory, record checksums/metadata, and
persist reviewer approval. Do not commit workflow JSON containing private
paths, model identifiers you cannot redistribute, or generated media.
