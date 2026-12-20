# HORRORVERSE AI — Image-to-Video Hardware and Model Feasibility Report

**Date:** 2026-12-20
**Target host:** kavyansh WSL (Ubuntu 24.04 on WSL 2, NVIDIA GeForce RTX 4080 Laptop GPU, 12 GB VRAM class)
**Repository:** <https://github.com/mahi80/horrorverse-ai>
**Status:** decision report for owner approval, updated with the post-approval smoke-test addendum in section 12. **The approved three-file model download and verification completed; the approved 704×480, 49-frame native smoke test failed with CUDA OOM before any frame was generated.** No custom nodes were installed, no animation code was implemented, and the Hindi narration pipeline and Piper default were not changed. Production animation remains unverified.

## 1. Decision requested

Approve one named local baseline model for the first real three-shot animation proof, or reject it and name an alternative.

- **Recommended first baseline for explicit approval: `Wan2.2-TI2V-5B`**, using ComfyUI-native nodes and the official ComfyUI-repackaged files listed in this report.
- Do **not** treat `Wan2.2-Fun-5B-Control-Camera`, `Wan2.2-Fun-A14B-Control-Camera`, `Wan2.2-I2V-A14B`, `Wan2.2-Animate-2-14B`, `LTX-2.5`, or `FramePack` as approved by this report. They are comparison candidates only.
- After explicit approval of `Wan2.2-TI2V-5B`, the next step is a controlled download, a native ComfyUI workflow, and one real three-shot local proof measured on kavyansh. That proof is not implemented in this increment.

The recommendation is based on fit for the existing 12 GB WSL + ComfyUI workstation, Apache-2.0 licensing, native ComfyUI support already present in the installed ComfyUI version, and manageable disk footprint. It is **not** a claim that Wan2.2-TI2V-5B has been tested or that its cinematic quality, character consistency, or camera adherence are already proven on this machine.

## 2. Scope, constraints, and non-goals

### Required product direction

The next visual milestone is cinematic animation rather than low-poly 3D, cartoon/stylized output, or a slideshow. The target qualities are:

- believable human proportions and facial expression;
- natural movement, blinking, and breathing;
- character consistency across shots;
- realistic Indian village/location detail;
- horror atmosphere and suspenseful pacing;
- cinematic camera behavior (static, dolly, pan, tilt, tracking, zoom where supported);
- deliberate still shots where motion would weaken the edit.

The project priority order remains:

1. Reliable WSL application;
2. story → screenplay → character bible → location bible → storyboard;
3. real Hindi image and voice generation proof;
4. one complete rendered horror episode;
5. vertical social teaser;
6. publishing integrations only after the core workflow.

### Constraints honored in this reports increment

- No video model weights were downloaded.
- No custom nodes were installed or configured.
- No animation provider or dashboard panel was implemented.
- Existing Hindi narration remains provider-selectable with **Piper as the unchanged default**; the optional Maya 2 Native provider is unchanged.
- Audio remains independent of video generation. Native-audio features in a video model must not replace the existing narration/audio pipeline or introduce unplanned music/SFX.
- Model weights, generated media, logs, credentials, `.env`, and database dumps remain outside Git.
- Any future animation backend must be a replaceable modular provider with immutable versioned assets and checksums, approval gates, persistent render jobs, and FFmpeg assembly.

### Scope of candidates

This report compares open-weight/local candidates that could run on or near a 12 GB GPU, plus one low-VRAM long-clip fallback. Cloud-only video APIs (for example hosted Veo, Kling, or Runway services) are out of scope for a local-first proof and are not listed as local candidates. Legacy models with clearly unsuitable output specs (for example 8 fps, 480p-only image-to-video) are included where verified to document why they are not recommended; they are not shortlisted for the first proof.

## 3. Verified kavyansh workstation baseline

All items in this section were observed directly or reported by read-only inspection on kavyansh on 2026-12-20. They are **verified facts** for this report.

| Item | Verified state |
|---|---|
| Host / OS | Windows host `kavyansh` (`192.168.1.7`), WSL 2 Ubuntu 24.04, kernel `6.18.58.1-microsoft-standard-WSL2` |
| GPU | NVIDIA GeForce RTX 4080 Laptop GPU, **12,282 MiB VRAM** total, driver 617.42; only a small baseline footprint was in use during the read-only inventory (sampled ~10–195 MiB across checks) |
| WSL CPU / memory | 8 logical CPUs; **~27 GiB RAM visible to WSL**, 16 GiB swap. The physical laptop is stated as 32 GB, but WSL's visible amount is the figure used for feasibility. |
| Disk | `/` 1007G total, 310G used, **647G available** as reported by `df -h` |
| Application repo | `/home/mahi/horror/horrorverse-ai`, branch `main`, baseline `c83477ab386b8b3b146b3a1ca3dd0422da8fca86` at inventory time; remote `https://github.com/mahi80/horrorverse-ai.git` |
| ComfyUI | `/home/mahi/ComfyUI`, version **0.49.0**, git commit **3c78661**; own `.venv` reports `torch 2.16.0+cu132` with CUDA available |
| Custom nodes | **None installed**; `custom_nodes` contains only stock/placeholder files (`example_node.py.example`, `websocket_image_save.py`, `__pycache__`) |
| Installed models | Only still-image checkpoint `models/checkpoints/v1-5-pruned-emaonly-fp16.safetensors` (~2 GB) plus stock config/placeholder files. **No video models are installed.** `diffusion_models`, `text_encoders`, `clip_vision`, `vae`, and `loras` contain only placeholders. |
| Existing workflow | `/home/mahi/horror/horrorverse-workflows/fear_still_api.json` only: 768×512 still image, 25 steps, `dpmpp_2m` / `karras`, with `HORRORVERSE_SEED`, `HORRORVERSE_POSITIVE_PROMPT`, and `HORRORVERSE_NEGATIVE_PROMPT` placeholders; observed still render ~7–10 s |
| Services | User systemd services for `ollama.service`, `comfyui.service`, and `horrorverse-api.service`; API is bound to `127.0.0.1:8000` |
| Existing voice pipeline | Piper `hi_IN-pratham-medium` remains the default with `TTS_PROVIDER=piper`; optional Maya 2 Native provider (`TTS_PROVIDER=maya`) uses an isolated subprocess and is unchanged by this report |

### Local ComfyUI Wan/related capability verified read-only

The installed ComfyUI 0.49.0 already contains relevant native nodes and bundled workflow templates. Presence of these files proves only that the software components exist; it does **not** prove execution, VRAM fit, speed, or output quality on kavyansh.

Verified in `/home/mahi/ComfyUI`:

- `comfy_extras/nodes_wan.py` defines native classes including:
  - `WanImageToVideo`
  - `WanCameraImageToVideo`
  - `Wan22ImageToVideoLatent`
  - `Wan22FunControlToVideo`
  - `WanFirstLastFrameToVideo`
  - `WanFunControlToVideo`
  - `WanFunInpaintToVideo`
  - `WanVaceToVideo`
  - `WanAnimateToVideo`
  - `WanAnimate2ToVideo`
- `comfy_extras/nodes_camera_trajectory.py` defines `WanCameraEmbedding` with camera-pose presets: `Static`, `Pan Up`, `Pan Down`, `Pan Left`, `Pan Right`, `Zoom In`, `Zoom Out`, `Anti Clockwise (ACW)`, `ClockWise (CW)`, plus width, height, length, and speed inputs.
- Bundled workflow templates include:
  - `video_wan2_2_5B_ti2v.json` — native Wan2.2 5B text/image-to-video workflow
  - `video_wan2_2_5B_fun_control.json`
  - `video_wan2_2_5B_fun_inpaint.json`
  - `video_wan2_2_14B_i2v.json`
  - `video_wan2_2_14B_fun_camera.json`
  - `video_wan2_2_14B_fun_control.json`
  - `video_wan2_2_14B_fun_inpaint.json`
  - `video_wan_animate2.json`
  - `video_wan_vace_14B_*.json`
  - `video_ltx2_5_i2v.json`
- The bundled `video_wan2_2_5B_ti2v.json` template uses only native nodes (`UNETLoader`, `CLIPLoader`, `VAELoader`, `LoadImage`, `Wan22ImageToVideoLatent`, `CLIPTextEncode`, `KSampler`, `ModelSamplingSD3`, `VAEDecode`, `CreateVideo`, `SaveVideo`) and points to:
  - `wan2.2_ti2v_5B_fp16.safetensors`
  - `wan2.2_vae.safetensors`
  - `umt5_xxl_fp8_e4m3fn_scaled.safetensors`
- That template's `Wan22ImageToVideoLatent` defaults to `1280×704`, length `121` frames, batch `1`; the sampler defaults to 20 steps, CFG 5, `uni_pc` / `simple`; `ModelSamplingSD3` uses shift 8. These are template defaults, not tuned HORRORVERSE settings.
- No bundled 5B Fun Camera template was found. The bundled Fun Camera template is `video_wan2_2_14B_fun_camera.json`, using 14B high/low-noise fp8 models and `WanCameraEmbedding` at `720×720`, 81 frames, with both `Zoom In` and `Static` examples.
- Bundled templates named `api_*` exist for hosted/API workflows; they are not local-weight feasibility evidence and were not treated as local candidates.

## 4. Evaluation criteria and relative weighting

For HORRORVERSE's first three-shot proof, the practical weighting is:

1. **Hardware fit (critical):** must run on 12 GB VRAM without corrupting the workstation or requiring unsupported hacks; avoid assuming a 14B–22B model fits because a quantization exists.
2. **ComfyUI compatibility (critical):** native nodes/templates, no required third-party custom nodes for the baseline; reproducibility and approval-gated workflow management matter more than maximum benchmark quality.
3. **Licensing (critical):** commercially usable terms with clear notice/attribution obligations and acceptable revenue/territory conditions.
4. **Cinematic output capability (high):** resolution/fps/duration, motion coherence, facial/body realism, lighting/atmosphere, and realistic Indian setting fidelity.
5. **Character consistency (high):** single-frame conditioning versus reference-image or multi-shot identity support.
6. **Camera control (medium-high):** explicit camera conditioning is preferred for the suspense shot, but prompt-driven camera direction is acceptable for a first proof if quality holds.
7. **Generation time / iteration loop (medium):** each shot must be reviewable and regenerable in a practical session; a very slow 12 GB offload path weakens iteration even if quality is high.
8. **Download/disk footprint (medium):** 647G is available, so disk alone is not the main blocker, but download and model-swap complexity should stay bounded for the first proof.

Quality ranking cannot be settled from model cards alone. No candidate is marked quality-verified until real local inference and human review are performed.

## 5. Candidate comparison matrix

Sizes are decimal GB (1 GB = 10^9 bytes) with GiB in parentheses where useful. "Official" means the upstream repository's weight files as observed via official Hugging Face file metadata; "ComfyUI" means Comfy-Org/ComfyUI repackaged files where available. Optional LoRAs/upscalers are excluded unless stated.

| Candidate (official version reviewed) | License | Task / capability | Output spec (official) | Download size (verified) | VRAM / 12 GB fit | Time evidence | Local ComfyUI 0.49.0 fit | Role / verdict |
|---|---|---|---|---|---|---|---|---|
| **Wan2.2-TI2V-5B** | Apache-2.0 | 5B hybrid T2V + I2V; image input as I2V; prompt-driven camera only | 720P (`1280×704` or `704×1280`), 24 fps, 121 frames / 5 s; aspect follows input image | Official weight files **34.18 GB** (31.83 GiB); ComfyUI minimal **18.14 GB** (16.90 GiB) | Official ComfyUI tutorial says 5B **should fit well on 8 GB VRAM** with native offloading; official standalone CLI says at least **24 GB** with offload flags. Local 12 GB fit is **not yet measured**; expected to depend on offload, resolution, frame count. | Official README states a 5 s 720P generation in **under 9 minutes** on a single consumer-grade GPU without specific optimization; no 12 GB laptop measurement. **Estimate:** materially slower on 12 GB with offload. | **Strongest fit:** bundled native 5B TI2V template and native nodes; no custom nodes needed. | **Recommended first baseline for explicit approval**, subject to measured local proof. |
| **Wan2.2-Fun-5B-Control-Camera** | Apache-2.0 | 5B camera-controlled model based on Wan2.2-TI2V-5B; explicit Pan Up/Down/Left/Right, Zoom In/Out and combinations; 121 frames / 24 fps training | Camera presets and combos; official card lists pan/zoom controls | Official large weight files **~24.67 GB** (diffusion 10.49 GB + VAE 2.82 GB + T5 11.36 GB; plus small tokenizers/configs) | No local 12 GB measurement. Official model card points to VideoX-Fun / custom wrappers; ComfyUI core has camera nodes, but 5B compatibility is **unverified**. | No verified 12 GB measurement; no official ComfyUI 5B timing table found. | **Weak/unverified:** no bundled 5B camera template; no 5B camera file found in Comfy-Org Wan2.2 repackaged listing on 2026-12-20; would likely need custom workflow wrapper. | **Promising later camera-control experiment only**, not first download; needs separate approval and verification. |
| **Wan2.2-Fun-A14B-Control-Camera** | Apache-2.0 | 14B camera control; official ComfyUI workflow exposes `WanCameraEmbedding` presets (Static, Pan Up/Down/Left/Right, Zoom In/Out, ACW/CW) | 640×640, 81 frames tested in official ComfyUI docs; template also uses 720×720, 81 frames; 24 fps class | ComfyUI fp8 high+low **30.60 GB** + Wan2.1 VAE **0.25 GB** + fp8 T5 **6.74 GB** = **37.59 GB** (35.01 GiB), optional Lightning LoRA not counted | Official measured on **RTX 4090D 24 GB** at 640×640/81 frames: fp8 **84% VRAM** (~20 GB), with 4-step LoRA **89% VRAM**. Not safe as a native 12 GB workflow without heavy offload/quantization; unverified locally. | Official ComfyUI docs on 4090D 24 GB: fp8 ~**536 s first / 513 s second**; fp8 + 4-step Lightning LoRA ~**108 s first / 71 s second**. 12 GB laptop likely much slower or OOM; estimate only. | Native nodes and bundled `video_wan2_2_14B_fun_camera.json` exist, but 14B weights are far above comfortable 12 GB. | **Not baseline:** strongest verified camera-control path, but 14B/24 GB-class. Revisit only after baseline proof if camera adherence fails. |
| **Wan2.2-I2V-A14B** | Apache-2.0 | MoE video model, 27B total / ~14B active; 480P and 720P I2V; prompt-driven camera | 480P / 720P | Official raw repo weight files **~126.2 GB** (high+low noise + T5 + VAE); ComfyUI fp8 **35.58 GB** (33.14 GiB); fp16 **64.15 GB** (59.74 GiB) | Official single-GPU example says at least **80 GB VRAM**. 12 GB would require community GGUF/custom quantizations and heavy offload, which are outside the native baseline and unverified. | No 12 GB measurement; not practical to estimate credibly. | Bundled 14B I2V blueprint/template and native nodes exist, but weight scale is wrong for unattended 12 GB runs. | **Not baseline:** higher-capacity Apache model, but 80 GB-class official hardware makes it impractical first proof. |
| **Wan2.2-Animate-2-14B** | Apache-2.0 | 14B end-to-end character animation from a reference image + driving video; identity preservation and text-driven viewpoint control; not a pure text-to-camera I2V model | 720P supported; 480P tested on 2× A800; default settings tuned for 8× A800 | Official repo large files **~82.50 GB** (two ~32.79 GB model files + CLIP/T5/VAE); Comfy-Org transformer files: int8_convrot **18.41 GB**, bf16 **34.55 GB** (full text/CLIP/VAE set adds more) | Official default tuning is 8× A800; not a 12 GB baseline. Local ComfyUI contains `WanAnimate2ToVideo` and `video_wan_animate2.json`, but actual 12 GB execution is unverified. | No local measurement; heavy cluster-class reference. | Native node/template exist locally, and official HF card listed ComfyUI as Todo at review time; compatibility with local 12 GB execution is unverified. | **Future character-performance option only:** best fit if a driving video/performance reference is required later; not first proof. |
| **LTX-2.5** | Custom `ltx-2.x-community-license-agreement` (gated; **not Apache-2.0**) | 22B DiT distilled/dev + Gemma 4 12B text encoder; I2V/T2V/V2V, native synchronized audio, native multishot, first-frame conditioning, custom encoder/prompt enhancer/duration head | Default I2V example 544×960, 121 frames, 24 fps; frames must satisfy `num_frames % 8 == 1`; width/height divisible by 32 | Transformer bf16 **42.02 GB**, comfy-int8 **21.50 GB**, NVFP4 **18.72 GB**; Gemma 4 12B text encoder bf16 **26.26 GB** / int8 **15.37 GB**; video VAE **1.47 GB**; audio VAE **0.36 GB**; distilled LoRA **8.90 GB**. Minimal int8 set **~38.71 GB** (36.06 GiB); bf16 set **~70.12 GB** (65.30 GiB). | 22B + 12B text encoder is far above 12 GB; official low-VRAM tips (`--quantization fp8-cast --offload cpu`) are not a 12 GB local proof. Fits disk but not comfortable VRAM. | No official 12 GB measurement; expect heavy offload/slow iteration if attempted. Native audio is unnecessary for HORRORVERSE's independent audio pipeline. | Bundled `video_ltx2_5_i2v.json` template exists, but template internals/12 GB execution unverified. | **Not baseline:** strongest feature set on paper, but gated custom license (revenue threshold) and 22B+12B hardware make it inappropriate for first local proof without explicit policy/hardware decision. |
| **Wan2.1-VACE-1.3B** | Apache-2.0 | 1.3B VACE for video editing/reference-to-video/masked generation; can take text plus optional video, mask, image, and source reference images | 480P recommended; official README says 720P possible but less stable than 480P | Official large weight files **~19.02 GB** (17.71 GiB): diffusion 7.15 GB + VAE 0.51 GB + T5 11.36 GB + small tokenizers/configs | 1.3B class is plausibly runnable on 12 GB at 480P with offload, but exact VACE-1.3B VRAM/time was not extracted and local fit is unverified; 720P is not recommended by upstream. | Official Wan2.1 efficiency table is an image; VACE-1.3B-specific numbers were not extracted. Related 1.3B T2V baseline cites 8.19 GB and ~4 min for 5 s 480P on desktop RTX 4090, **not a VACE measurement**. | Core `WanVaceToVideo` node exists, but no bundled 1.3B VACE template was found (bundled VACE templates are 14B). | **Optional reference-conditioning R&D candidate only:** older, 480P-focused, not the first cinematic 720P proof. |
| **HunyuanVideo-I2V** | Custom `tencent-hunyuan-community` license (not Apache-2.0) | 13B-class I2V (Tencent Hunyuan video framework); supports up to 720P and 129 frames / 5 s | 720P, up to 129 frames | Official repo large files **~30.20 GB** (transformer 27.91 GB + VAE 0.99 GB + two LoRAs 1.31 GB); additional text-encoder/dependency weights may apply and are not counted here | Official table: **minimum 60 GB VRAM for 720p**, tested on single 80 GB GPU; recommended 80 GB. Not feasible natively on 12 GB. | Official multi-GPU latency table exists; single 12 GB performance not applicable without heavy community quantization. | Official open-source plan lists ComfyUI; local native fit/12 GB not evaluated because hardware rules it out. | **Excluded from baseline:** 60 GB minimum and custom territory/commercial terms require legal review. |
| **CogVideoX-5b-I2V** | Custom CogVideoX license (`other`; not Apache-2.0) | 5B image-to-video; English-only prompts; no dedicated camera-control API | **720×480 only**, 8 fps, 6 s, 49 frames typical | Official repo **~21.64 GB** (20.15 GiB): transformer 11.25 GB + T5 9.52 GB + VAE 0.86 GB | Diffusers BF16 uses **from 5 GB VRAM** with sequential CPU offload/tiling/slicing; without optimizations peak can be ~3× the table value, and sequential offload is slow. Technically fits 12 GB with compromises. | Official table: single A100 ~**180 s** for 50 steps, H100 ~**90 s** (with optimizations). 12 GB laptop likely slower; still limited by 8 fps/480p. | Not verified locally; older ComfyUI ecosystem support exists but no native 5B CogVideoX template was found in the bundled list. | **Excluded from baseline:** 8 fps/480p and English-only output are below cinematic target; custom license needs review. |
| **FramePack** | Official repository `LICENSE` is Apache-2.0 | 13B next-frame-section prediction I2V; laptop-GPU support; desktop Gradio app, not ComfyUI-native | Official claim: up to 60 s at 30 fps (1800 frames) on minimum 6 GB VRAM class; no explicit camera-control API beyond prompt | Official README says downloads **exceed 30 GB**; exact file breakdown not enumerated here | Official minimum **6 GB VRAM** on RTX 30XX/40XX/50XX fp16/bf16; 12 GB laptop is within stated class. However, 13B weights require >=30 GB download and likely heavy paging/offload. | Official: desktop RTX 4090 ~**2.5 s/frame** unoptimized or ~**1.5 s/frame** with TeaCache; 3070ti/3060 laptops ~**4×–8× slower**. Derived estimate for a 121-frame clip on a 12 GB laptop class: roughly **12–40 minutes** (4×–8× of ~3–5 min desktop), before UI overhead; not measured on kavyansh. | No official ComfyUI integration found; local ComfyUI has no bundled FramePack template; requires separate Gradio runtime. | **Fallback for very long low-VRAM clips only:** no native ComfyUI/approval integration, slow laptop iteration, prompt-only camera. Not baseline for controlled horror shots. |

## 6. Detailed assessment by candidate

### 6.1 Wan2.2-TI2V-5B — recommended first baseline

**Verified facts**

- Official model card: <https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B>
- Official code: <https://github.com/Wan-Video/Wan2.2>
- Official ComfyUI tutorial: <https://docs.comfy.org/tutorials/video/wan/wan2_2>
- Official ComfyUI repackaged weights: <https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged>
- License: **Apache-2.0**; commercial use is permitted under Apache-2.0 with license/notice retention. This is a license summary, not legal advice.
- Model is a 5B hybrid T2V/I2V model; official 720P output (`1280×704` or `704×1280`) at 24 fps, 121 frames / 5 seconds; when given an image, aspect ratio follows the input image.
- Official ComfyUI docs state this 5B version "should fit well on 8GB vram with the ComfyUI native offloading"; official standalone single-GPU CLI documents at least 24 GB VRAM when using `--offload_model True --convert_model_dtype --t5_cpu`. These statements come from different stacks and **neither is a measurement on kavyansh's 12 GB GPU**.
- Official README says: "Without specific optimization, TI2V-5B can generate a 5-second 720P video in under 9 minutes on a single consumer-grade GPU." This is an official claim, not a kavyansh benchmark.
- Download sizes verified from official file metadata:
  - Official repo weight files: diffusion split `9,825,014,472 + 9,995,661,736 + 178,558,176 = 19,999,234,384` bytes (~20.00 GB), `Wan2.2_VAE.pth` 2,818,839,170 bytes (~2.82 GB), `models_t5_umt5-xxl-enc-bf16.pth` 11,361,920,418 bytes (~11.36 GB); total **34,179,993,972 bytes = 34.18 GB (31.83 GiB)**, excluding small tokenizer/config files (~0.02 GB).
  - Official ComfyUI repackaged minimal set: `wan2.2_ti2v_5B_fp16.safetensors` 9,999,658,848 bytes (10.00 GB), `wan2.2_vae.safetensors` 1,409,400,960 bytes (1.41 GB), `umt5_xxl_fp8_e4m3fn_scaled.safetensors` 6,735,906,897 bytes (6.74 GB); total **18,144,966,705 bytes = 18.14 GB (16.90 GiB)**.
- Local ComfyUI v0.49.0 already bundles `video_wan2_2_5B_ti2v.json` and native nodes; custom nodes are **not required** for this workflow. Template defaults: 1280×704, 121 frames, 20 steps, CFG 5, `uni_pc`, `simple`, shift 8, with `LoadImage` start-frame input.
- Local custom-node directory has no third-party nodes, which reduces supply-chain and reproducibility risk for this path.

**Estimates (not measured)**

- On the RTX 4080 Laptop 12 GB GPU, the 18.14 GB ComfyUI file set is expected to fit in 647 GB free disk easily. During inference, the DiT, T5 text encoder, and VAE will need ComfyUI offloading/sequential loading; whether 1280×704 × 121 frames fits without OOM or swapping to CPU is unknown until measured.
- A rough engineering estimate is **materially slower than the official "under 9 minutes" desktop claim** on a 12 GB laptop, plausibly in the tens of minutes per 121-frame 720P shot with offload; shorter lengths (for example 49 frames) or lower resolution (for example 704×480) should be faster. This is an estimate only and must not be used as a scheduling promise.
- For the three-shot proof, shorter 3–5 s clips and 480P first smoke tests are likely the fastest route to a successful pipeline check before attempting full 720P; this is a testing strategy, not an output guarantee.
- Character consistency is expected to depend on approved still images and prompt/reference continuity; single-start-frame I2V has no multi-reference identity lock in this baseline.

**Unverified assumptions / risks**

- Actual VRAM peak, OOM behavior, and wall-clock time on kavyansh are unverified.
- Quality for Indian village realism, horror lighting, facial/eye/blink/breath motion, hand stability, and temporal flicker is unverified; no local inference has been run.
- Camera adherence using prompt language (static/dolly/pan/tilt/zoom) is unverified; there is no native camera embedding in the 5B TI2V template.
- Whether the bundled ComfyUI template needs CPU-offload tuning for 12 GB, and the best resolution/frame/step combination for HORRORVERSE, are unverified.
- No native audio is needed; the video output must be assembled with the existing Hindi narration pipeline via FFmpeg.

**Recommendation:** approve `Wan2.2-TI2V-5B` as the first named model and permit downloading only the three ComfyUI repackaged files above into `/home/mahi/ComfyUI/models/` outside Git, then run a measured small-scope proof. Do not approve additional models in the same step.

### 6.2 Wan2.2-Fun-Camera-Control family (5B and 14B) — camera control is real but path is heavier

**Verified facts**

- 5B official model card: <https://huggingface.co/alibaba-pai/Wan2.2-Fun-5B-Control-Camera> — Apache-2.0, based on `Wan-AI/Wan2.2-TI2V-5B`, trained at 121 frames / 24 fps, multilingual; official examples list Pan Up, Pan Down, Pan Left, Pan Right, Pan Up+Left, Pan Up+Right, Zoom In, Zoom Out. Official repo points to VideoX-Fun / ComfyUI wrapper guidance and lists offload modes including `model_cpu_offload`, `model_cpu_offload_and_qfloat8`, `sequential_cpu_offload` in its code/examples.
- 5B official file sizes: `diffusion_pytorch_model.safetensors` 10,491,690,400 bytes (10.49 GB), `Wan2.2_VAE.pth` 2,818,839,170 bytes (2.82 GB), `models_t5_umt5-xxl-enc-bf16.pth` 11,361,920,418 bytes (11.36 GB); large weight files total **24.67 GB (22.98 GiB)**, plus small tokenizer/config files.
- Official ComfyUI Fun Camera tutorial: <https://docs.comfy.org/tutorials/video/wan/wan2-2-fun-camera> documents a **14B** workflow (`video_wan2_2_14B_fun_camera.json`) and links `Wan2.2-Fun-A14B-Control-Camera`; it uses two high/low-noise 14B fp8 models, `wan_2.1_vae.safetensors`, `umt5_xxl_fp8_e4m3fn_scaled.safetensors`, and optional Wan2.2-Lightning 4-step LoRA. It does not document a native 5B camera workflow.
- Official ComfyUI tutorial measurement on **RTX 4090D 24 GB**, 640×640, 81 frames:
  - fp8_scaled without acceleration LoRA: **84% VRAM**, ~**536 s** first generation / ~**513 s** second generation.
  - fp8_scaled + 4-step Lightning LoRA: **89% VRAM**, ~**108 s** first / ~**71 s** second generation. The docs note the accelerated LoRA may reduce video dynamics and is enabled by default in the template, with two versions provided.
- Official Comfy-Org repackaged file sizes for 14B camera: high-noise and low-noise `wan2.2_fun_camera_{high,low}_noise_14B_fp8_scaled.safetensors` at 15,301,408,048 bytes each (30.60 GB total), `wan_2.1_vae.safetensors` 253,815,318 bytes (0.25 GB), `umt5_xxl_fp8_e4m3fn_scaled.safetensors` 6,735,906,897 bytes (6.74 GB); minimal set **37.59 GB (35.01 GiB)**, excluding optional LoRA files.
- Local ComfyUI v0.49.0 contains `WanCameraImageToVideo`, `WanCameraEmbedding`, and bundled `video_wan2_2_14B_fun_camera.json`, but no bundled 5B Fun Camera template. No `wan2.2_fun_camera_5B` file was present in the Comfy-Org Wan2.2 repackaged listing checked on 2026-12-20.

**Estimates / unverified assumptions**

- On kavyansh 12 GB, the 14B path would require substantial offloading/quantization not demonstrated by the official 24 GB measurement; it is likely to be slow and/or OOM in default form. This is unverified and not recommended as the first download.
- Native compatibility of the 5B Fun Camera weights with ComfyUI's `WanCameraEmbedding`/`WanCameraImageToVideo` nodes is not proven; upstream points to custom wrappers. Installing third-party custom nodes is explicitly out of scope for this increment.
- Any claim that 5B Fun Camera achieves specific camera adherence or 12 GB latency is unverified.

**Recommendation:** do not approve either Fun Camera variant now. Keep the family as a documented phase-2 option if the baseline Wan2.2-TI2V-5B proof shows camera prompting is insufficient. The 5B camera variant would need a separate compatibility plan (custom nodes/wrapper) and explicit approval; the 14B variant is hardware-inappropriate for the 12 GB baseline.

### 6.3 Wan2.2-I2V-A14B — capable but 80 GB-class official hardware

**Verified facts**

- Official model card: <https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B>
- License **Apache-2.0**; MoE with 27B total and ~14B active parameters; supports 480P and 720P; prompt-driven camera.
- Official single-GPU example says the command can run on a GPU with at least **80 GB VRAM**.
- Official ComfyUI repackaged minimal sets: fp8 **35.58 GB (33.14 GiB)** for two fp8 diffusion models + T5 + Wan2.1 VAE; fp16 **64.15 GB (59.74 GiB)**. Official raw repository weight files total ~**126.2 GB** (high/low noise split models + T5 + VAE) as observed from file metadata.
- Local ComfyUI has native 14B I2V nodes/templates (`video_wan2_2_14B_i2v.json` exists in the bundled template list).

**Estimates / unverified assumptions**

- Running 14B A14B on 12 GB would require community GGUF/custom quantization and aggressive offloading, which are not native baseline components. Even then, iteration speed and quality tradeoffs are unknown.
- Quality and character consistency advantages over 5B are expected from larger capacity but are not measured here and cannot justify the hardware risk for the first proof.

**Recommendation:** not approved for the first proof; retain as a future upgrade if the 12 GB baseline succeeds and the owner later provides stronger hardware or explicitly accepts slow offload experiments.

### 6.4 Wan2.2-Animate-2-14B — future character-performance path

**Verified facts**

- Official model card: <https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B>; released 2026-08-07; **Apache-2.0**.
- 14B end-to-end character animation from a reference image + driving video; official card emphasizes identity preservation and text-driven viewpoint control; dilution/distillation variant supports 10 steps / CFG 1.0; default settings are tuned for **8× A800 GPUs**, 720P supported, 480P tested on 2× A800.
- Official repo large weight files total ~**82.50 GB** (two 32,789,901,704-byte bf16 model files plus CLIP/T5/VAE files). Comfy-Org repackaged transformer files observed: `wan2.2_animate_14B_bf16.safetensors` 34,549,787,368 bytes (~34.55 GB) and `wan2.2_animate_14B_int8_convrot.safetensors` 18,413,068,672 bytes (~18.41 GB); full text-encoder/CLIP/VAE files add more.
- Official HF card listed ComfyUI integration as Todo at review time. Local ComfyUI 0.49.0 already contains `WanAnimate2ToVideo` and bundled `video_wan_animate2.json`, which is a positive sign for future integration but does not prove 12 GB feasibility.

**Estimates / unverified assumptions**

- This model requires a driving performance video as input; it is not a pure text-to-shot camera model. It may be valuable later for "character reference image + prerecorded motion" shots, but creating driving video is an extra pipeline step.
- 12 GB execution is unverified; official tuning indicates multi-GPU A800 deployment and heavy weights.

**Recommendation:** document as a future character-animation option only. Do not download or install for the first proof.

### 6.5 LTX-2.5 — strong features, custom license and heavy weights

**Verified facts**

- Official model card: <https://huggingface.co/Lightricks/LTX-2.5>; gated (`gated: auto`) with license identifier `ltx-2.x-community-license-agreement` (not Apache-2.0).
- Official license text reviewed at <https://github.com/Lightricks/LTX-2/blob/main/LICENSE-2_x> (dated 2026-08-11, amended 2026-11-11): free commercial/production use for entities under **$10M annual revenue**; entities at or above that threshold require a paid Commercial Use Agreement; revenue is aggregated across subsidiaries/affiliates/common control; fine-tune transfers may require a paid license; derivatives must be distributed under the same agreement; notices/agreement must be retained and restrictions passed through; no rights are claimed in outputs; AI regulation/watermark/provenance obligations and acceptable-use restrictions apply (including no non-consensual impersonation/deepfakes, fraud/disinformation, and no competing product use without a commercial license). **This is a summary, not legal advice; owner/legal review is required before commercial use.**
- Model card: 22B DiT distilled/dev transformers plus Gemma 4 12B text encoder; supports I2V, T2V, V2V, native synchronized audio, native multishot generation with identity/environment/lighting/voice/style across cuts, first-frame conditioning; default I2V example 544×960, 121 frames, 24 fps; frames must satisfy `num_frames % 8 == 1`, width/height divisible by 32.
- Official Hugging Face metadata sizes:
  - `diffusion_models/ltx-2.5-22b-dev-transformer-bf16.safetensors` 42,018,190,584 bytes (42.02 GB)
  - `diffusion_models/ltx-2.5-22b-distilled-transformer-bf16.safetensors` 42,018,190,584 bytes (42.02 GB)
  - `diffusion_models/ltx-2.5-22b-dev-transformer-comfy-int8-convrot.safetensors` 21,504,034,224 bytes (21.50 GB)
  - `diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors` 21,504,034,224 bytes (21.50 GB)
  - `diffusion_models/ltx-2.5-22b-distilled-transformer-nvfp4.safetensors` 18,721,548,408 bytes (18.72 GB)
  - `text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors` 26,263,258,182 bytes (26.26 GB)
  - `text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors` 15,372,969,374 bytes (15.37 GB)
  - `vae/ltx-2.5-video-vae-bf16.safetensors` 1,472,223,346 bytes (1.47 GB); `vae/ltx-2.5-audio-vae-bf16.safetensors` 364,866,540 bytes (0.36 GB)
  - Optional distilled LoRA `loras/ltx-2.5-22b-distilled-lora-450-bf16.safetensors` 8,899,889,568 bytes (8.90 GB); latent upscalers not included.
  - Minimal int8 set (one transformer + int8 text encoder + video/audio VAEs): **38,714,093,484 bytes = 38.71 GB (36.06 GiB)**. Equivalent bf16 set: **70,119,138,652 bytes = 70.12 GB (65.30 GiB)**, excluding optional LoRA/upscalers.
- Official ComfyUI templates are bundled in the installed ComfyUI (`video_ltx2_5_i2v.json`, etc.); official low-VRAM tips mention `--quantization fp8-cast --offload cpu`.

**Estimates / unverified assumptions**

- 12 GB local execution is unverified and likely requires heavy offload; weights alone exceed 12 GB even at int8. Generation time may be very long on a laptop GPU; no local benchmark exists.
- Native synchronized audio and multishot features are not needed for HORRORVERSE's audio-independent pipeline and would have to be disabled/ignored to avoid diverging from the existing narration/Piper track.
- Actual quality/identity/camera consistency on 12 GB with quantization is unverified.

**Recommendation:** not approved for the first proof due to hardware class, gated access, and custom commercial license thresholds. Re-evaluate only if the owner provides higher-memory hardware or explicitly accepts the license terms and slow quantization path.

### 6.6 Wan2.1-VACE-1.3B — possible reference-conditioning experiment, not a cinematic baseline

**Verified facts**

- Official model card: <https://huggingface.co/Wan-AI/Wan2.1-VACE-1.3B>; official Wan2.1 code: <https://github.com/Wan-Video/Wan2.1>. License **Apache-2.0**.
- Official Wan2.1 README says VACE-1.3B supports **480P** and that 720P is possible but less stable; VACE accepts text prompt and optional video, mask, image, and source reference images.
- Official repo large files: diffusion 7,146,067,848 bytes (7.15 GB) + VAE 507,609,880 bytes (0.51 GB) + T5 11,361,920,418 bytes (11.36 GB) + small tokenizers/configs; large-weight total **19,015,598,146 bytes = 19.02 GB (17.71 GiB)**.
- Local ComfyUI core has `WanVaceToVideo` and bundled VACE templates are 14B variants; no bundled VACE-1.3B template was found.

**Estimates / unverified assumptions**

- A 1.3B model is plausibly within 12 GB at 480P with offload, but exact VACE-1.3B peak VRAM and latency on kavyansh are unverified. The official efficiency figure is an image and was not extracted; do not treat the related 1.3B T2V ~4 min/480P/RTX4090 claim as a VACE measurement.
- Reference images may help character consistency, but 480P and older architecture make this a poor first choice for the cinematic 720P proof.

**Recommendation:** keep as a later R&D option for reference-conditioning/editing; not approved for first proof.

### 6.7 HunyuanVideo-I2V — excluded on VRAM and license review

**Verified facts**

- Official model card: <https://huggingface.co/tencent/HunyuanVideo-I2V>; license `tencent-hunyuan-community` (custom, not Apache-2.0).
- Official requirements: 720P generation minimum **60 GB peak GPU memory**, tested on a single 80 GB GPU, recommended 80 GB for better quality; supports up to 720P and 129 frames (5 s).
- Official repo large files total ~**30.20 GB** including transformer 27,907,567,620 bytes (27.91 GB), VAE 986,000,558 bytes (0.99 GB), and two LoRAs (653,273,658 bytes each, ~1.31 GB total); additional dependency/text-encoder weights are not counted in that repo sum.
- Official open-source plan lists ComfyUI as a plan item; local 12 GB execution was not attempted because official memory minimum is far above target.

**Unverified / assessment**

- The custom Hunyuan Community license requires legal review for commercial/territorial terms; no commercial conclusion is made here.
- Heavy community quantization might change memory behavior but is not a supported native 12 GB baseline and would add unverified custom-node risk.

**Recommendation:** exclude. Do not download.

### 6.8 CogVideoX-5b-I2V — excluded on output quality and custom license

**Verified facts**

- Official model card: <https://huggingface.co/zai-org/CogVideoX-5b-I2V>; license is a custom CogVideoX license (`other`), linked from the model card; commercial terms require legal review before use.
- Official specs: 5B parameter class, **720×480 only**, **8 fps**, 6 seconds, English-only prompts, no dedicated camera control.
- Official memory table: Diffusers BF16 **from 5 GB VRAM** with sequential CPU offload/tiling/slicing; without optimizations peak memory can be about 3× higher and speed increases about 3–4×. Official single-A100 50-step time ~180 s, single-H100 ~90 s (with memory optimizations).
- Official repo file sizes total **21,637,328,748 bytes = 21.64 GB (20.15 GiB)** (transformer 11.25 GB + T5 9.52 GB + VAE 0.86 GB).

**Unverified / assessment**

- It technically fits 12 GB with sequential offload, but 8 fps and 480p are below the cinematic target and sequential offload on a laptop would be slow. No local test was performed.
- ComfyUI local compatibility for this specific model was not verified; no bundled CogVideoX template was in the local template list reviewed.

**Recommendation:** exclude from the first proof. Only revisit if a low-VRAM legacy comparison is explicitly requested.

### 6.9 FramePack — low-VRAM long-clip fallback, not ComfyUI baseline

**Verified facts**

- Official repository: <https://github.com/lllyasviel/FramePack>; repository `LICENSE` is Apache-2.0.
- Official README describes 13B next-frame-section prediction for I2V, laptop GPU support, and minimum **6 GB GPU VRAM** (Nvidia RTX 30XX/40XX/50XX, fp16/bf16, Linux/Windows); official claim of generating 60-second 30 fps video (1800 frames) with the 13B model at 6 GB minimum.
- Official download requirement: more than **30 GB** from Hugging Face; desktop Gradio GUI (`demo_gradio.py`), Python 3.10 recommended, torch cu126; no official ComfyUI integration found.
- Official speed claims: desktop RTX 4090 ~2.5 s/frame unoptimized or ~1.5 s/frame with TeaCache; 3070ti/3060 laptops ~4×–8× slower. No explicit camera-control API beyond prompt text.
- Local ComfyUI has no bundled FramePack template.

**Estimates / unverified assumptions**

- Derived estimate for a short 121-frame clip on a 12 GB laptop class, using the official desktop range and 4×–8× laptop factor: roughly **12–40 minutes** per clip before UI overhead. This is a derived estimate, not a kavyansh measurement.
- 60-second 1800-frame clips would take hours on this laptop class; long-form clip claims are not practical for fast iteration of a three-shot sequence.
- License status of weights versus repository code should be rechecked before commercial use; no local test was performed.

**Recommendation:** fallback consideration for long clips only if a future need outweighs slow iteration and lack of ComfyUI integration. Not approved for first proof.

## 7. Explicit separation of verified facts, estimates, and unverified assumptions

### Verified facts

1. kavyansh currently has an RTX 4080 Laptop GPU with **12,282 MiB VRAM**, ~27 GiB WSL-visible RAM, 8 logical CPUs, and ~647G free disk.
2. ComfyUI is **0.49.0** at commit `3c78661` with CUDA-enabled `torch 2.16.0+cu132`, **no third-party custom nodes**, and **no video model weights installed**.
3. ComfyUI 0.49.0 already bundles native Wan2.2 5B TI2V nodes/template and native camera/Animate2/VACE/LTX-2.5-related templates; the Wan2.2 5B TI2V template requires no custom nodes.
4. Official model cards and file metadata establish the licenses, capabilities, VRAM statements, and download sizes listed above as of 2026-12-20.
5. Wan2.2-TI2V-5B is Apache-2.0 and has an official ComfyUI-native 5B path with a minimal **18.14 GB** repackaged file set.
6. Wan2.2-Fun Camera has a native ComfyUI workflow only for **14B** in official docs and the local bundle; its official 24 GB timing/VRAM measurements are not a 12 GB result.
7. LTX-2.5 is gated under a custom community license with a **$10M annual-revenue commercial threshold**, and its weights are far above 12 GB even at int8.
8. Wan2.2-I2V-A14B official single-GPU example requires at least 80 GB VRAM; HunyuanVideo-I2V requires at least 60 GB at 720p; Wan2.2-Animate-2-14B default tuning is 8× A800.
9. Existing Hindi narration code and Piper default were not modified; no video weights, custom nodes, generated media, logs, or secrets were added to Git by this increment.

### Estimates (engineering projections, not measured on kavyansh)

1. Wan2.2-TI2V-5B is the most likely candidate to run on 12 GB using ComfyUI native offloading, but actual peak VRAM and speed are unknown; expect slower than the official under-9-minute desktop statement, potentially tens of minutes per 121-frame 720P shot, with 480P/shorter clips as faster smoke tests.
2. Prompt-driven camera moves in Wan2.2-TI2V-5B may be sufficient for an establishing shot and a suspense shadow reveal, but explicit camera-control workflows are more reliable on paper; this must be tested with real outputs.
3. Wan2.2-TI2V-5B single-start-frame I2V will likely need approved storyboard stills and carefully constrained prompts for character consistency; it has no multi-reference identity lock.
4. FramePack on a 12 GB laptop class might take roughly 12–40 minutes for a 121-frame clip based on official desktop per-frame claims and 4×–8× laptop slowdown; this is derived, not measured.
5. A 14B or 22B model with community quantization/offload could fit disk and perhaps avoid OOM, but iteration speed, setup complexity, and custom-node risk are expected to be significantly worse than the 5B native baseline.

### Unverified assumptions / open questions requiring post-approval tests

1. Whether Wan2.2-TI2V-5B 720P (`1280×704×121`) runs without OOM on 12 GB and what exact offload/resolution/frame/step settings are needed.
2. Actual kavyansh wall-clock time, peak `nvidia-smi` VRAM, temperature/thermal throttling, and stability across consecutive shots.
3. Subjective cinematic quality: realistic Indian village at night, believable facial/body movement, blinking/breathing, hand/limb stability, temporal coherence, absence of flicker/artifacts, and horror atmosphere.
4. Character identity consistency across three separate shots when each shot is conditioned on a different approved still.
5. Prompt adherence for static, dolly/pan/tilt/tracking/zoom camera moves; no dedicated camera-control conditioning in TI2V-5B.
6. Whether Wan2.2-TI2V-5B follows Hindi/Hinglish setting cues well enough, or whether English prompts translated from the storyboard are required; local prompt-language behavior is untested.
7. License compliance details for Apache-2.0 notice bundling and any third-party components in repackaged files; legal counsel should confirm before commercial publication.
8. Whether any future pipeline needs reference-image conditioning (VACE or Animate-2) or explicit camera conditioning (Fun Camera); this depends on the three-shot proof outcome.
9. Exact file layout and VRAM behavior of the ComfyUI repackaged files when loaded by the bundled template; model download integrity hashes will be recorded before use.

## 8. Recommendation and approval gate

### Recommended approval

**Name to approve: `Wan2.2-TI2V-5B`.**

If the owner approves, the next increment may:

1. Download **only** the official ComfyUI-repackaged files into `/home/mahi/ComfyUI/models/` outside Git:
   - `split_files/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors` (9,999,658,848 bytes)
   - `split_files/vae/wan2.2_vae.safetensors` (1,409,400,960 bytes)
   - `split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors` (6,735,906,897 bytes)
   from `Comfy-Org/Wan_2.2_ComfyUI_Repackaged` at <https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged> (minimal total **18.14 GB / 16.90 GiB**).
2. Record download URLs, file sizes, SHA-256 checksums, and license notices outside Git (or in non-sensitive docs metadata as appropriate; never commit weights).
3. Export a local API-format workflow from the bundled `video_wan2_2_5B_ti2v.json` with explicit placeholder tokens, keeping workflow JSON outside Git or as a sanitized non-secret example only.
4. Run a real measured local proof after approving model use:
   - first a 1–2 s/low-resolution smoke test to verify load, OOM behavior, and timing;
   - then one real three-shot sequence using approved storyboard stills:
     1. establishing Indian village at night with environmental movement;
     2. character close-up with believable facial/body movement;
     3. suspenseful shadow reveal with controlled camera movement (prompt-driven or intentionally static if camera control is weak);
   - optionally keep any intentional still shot and document why.
5. Record actual WSL paths, model/workflow files, load time, generation time, peak VRAM (`nvidia-smi`), resolution, frame count/fps, output codec, FFprobe info, playback check, and visual-review verdict.
6. Assemble the animated sequence with the existing **Hindi narration track** via FFmpeg, preserving the existing narration audio and avoiding any generated music/SFX or sync changes. Preserve the existing soundtrack input-ordering fix and `stream_disposition=default` playback test.
7. Add a modular animation-provider boundary and real dashboard shot-animation panel only after the backend proof works; no fake/simulated generation, no unreviewed auto-assembly, and approval/rejection/versioning/regeneration are mandatory before episode use.

### Not approved by this report

- No download of any video model beyond the explicitly approved named model.
- No installation of custom nodes or third-party wrappers.
- No switch to another model (including Fun Camera, A14B, LTX-2.5, Animate-2, VACE, FramePack, Hunyuan, CogVideoX).
- No change to `TTS_PROVIDER=piper` or to the existing Hindi narration pipeline.
- No publishing or social integration work ahead of the core workflow.

## 9. Post-approval three-shot proof plan (pending model approval)

This plan is a proposal only; nothing in it has been executed.

### Proposed shot setup

| Shot | Visual requirement | First baseline method | Acceptance evidence |
|---|---|---|---|
| 1 | Establishing Indian village at night; environmental movement (wind, trees, lamp flicker, distant shadow) | Approved still → Wan2.2-TI2V-5B I2V; prompt describes slow cinematic drift/handheld feel and restrained environmental motion; keep motion natural | 3–5 s clip, valid MP4, visually reviewed; no distorted architecture; readable horror atmosphere |
| 2 | Character close-up; believable facial/body movement, blinking/breathing | Approved character-bible still → Wan2.2-TI2V-5B I2V; constrained prompt; compare multiple seeds/versions; reject identity drift | 3–5 s clip; face consistency vs approved still; human review of eyes/expression; checksummed version |
| 3 | Suspenseful shadow reveal with controlled camera movement | Approved location still → Wan2.2-TI2V-5B I2V; prompt-specified slow dolly/zoom/pan; if camera adherence is poor, consider static suspense shot and document gap; do not silently fake motion | 3–5 s clip; camera/suspense behaves as reviewed; approval/rejection recorded |

Because Wan2.2-TI2V-5B has no dedicated camera embedding in the native 5B template, camera control is **prompt-driven and must be judged from real output**. If it fails the suspense camera requirement and the owner wants explicit camera control, the next decision gate is a separate feasibility/approval step for a camera-control model (most likely requiring 14B-class hardware or accepting slow offload, not a silent switch).

### Required measurement and evidence format after approval

- Exact checked-out Git SHA and workflow/model identifiers.
- WSL paths of model files, workflow JSON, stills, outputs; never commit generated media to Git.
- GPU model/driver, peak and idle VRAM, WSL memory before/after, swap activity if relevant.
- Per-shot: resolution, frame count, fps, requested duration, actual duration, generation wall time, load time, sampler settings, seed, model file hashes.
- FFprobe JSON summary and full decode return code; playback check; audio track preservation evidence.
- Ruff and pytest results on kavyansh after implementation; exact pass count and warnings.
- Human review outcome per shot (approved/rejected/needs changes) and any known artifacts; no claim of cinematic quality without viewing the rendered files.

## 10. Official sources reviewed

All sources below are official model author, Comfy-Org, ComfyUI documentation, or project repositories; no third-party SEO/blog claims were used as primary evidence.

1. Wan2.2-TI2V-5B model card — <https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B>
2. Wan2.2 code repository — <https://github.com/Wan-Video/Wan2.2>
3. ComfyUI Wan2.2 documentation — <https://docs.comfy.org/tutorials/video/wan/wan2_2>
4. Comfy-Org Wan2.2 repackaged models — <https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged>
5. Wan2.2-I2V-A14B model card — <https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B>
6. Wan2.2-Fun-5B-Control-Camera model card — <https://huggingface.co/alibaba-pai/Wan2.2-Fun-5B-Control-Camera>
7. Wan2.2-Fun-A14B-Control-Camera model card — <https://huggingface.co/alibaba-pai/Wan2.2-Fun-A14B-Control-Camera>
8. ComfyUI Wan2.2 Fun Camera tutorial — <https://docs.comfy.org/tutorials/video/wan/wan2-2-fun-camera>
9. Wan2.2-Animate-2-14B model card — <https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B>
10. Wan2.1-VACE-1.3B model card — <https://huggingface.co/Wan-AI/Wan2.1-VACE-1.3B>
11. Wan2.1-VACE-14B / Wan2.1 README — <https://huggingface.co/Wan-AI/Wan2.1-VACE-14B> and <https://github.com/Wan-Video/Wan2.1>
12. LTX-2.5 model card — <https://huggingface.co/Lightricks/LTX-2.5>
13. LTX-2.x license text — <https://github.com/Lightricks/LTX-2/blob/main/LICENSE-2_x>
14. LTX official ComfyUI integration docs — <https://docs.ltx.video/open-source-model/integration-tools/comfy-ui>
15. FramePack repository and license — <https://github.com/lllyasviel/FramePack>
16. HunyuanVideo-I2V model card — <https://huggingface.co/tencent/HunyuanVideo-I2V>
17. CogVideoX-5b-I2V model card — <https://huggingface.co/zai-org/CogVideoX-5b-I2V>
18. Local read-only kavyansh inspection: `/home/mahi/ComfyUI` (version 0.49.0, commit `3c78661`), bundled workflow templates, `comfy_extras/nodes_wan.py`, `comfy_extras/nodes_camera_trajectory.py`, model directory listing, and system inventory.

## 11. Verification discipline for this report

- **Verified facts** in this document were obtained from read-only inspection or official primary sources; official file sizes were read from Hugging Face file metadata without downloading weight files.
- **Estimates** are explicitly labeled and are not acceptance evidence.
- **Unverified assumptions** are explicitly listed in section 7 and must be tested after owner approval.
- No `.env`, credentials, logs, model weights, or generated media are included in this increment.
- The existing Hindi narration provider default, Piper fallback behavior, FFmpeg soundtrack input-ordering fix, and `stream_disposition=default` playback test are preserved unchanged.

**Approval line:** `Approved model: ____________________  Date: ____________  Approved by: ____________________`

Until that line is completed with an explicitly named model, no video model weight download, custom-node installation, or animation implementation may begin.

## 12. Post-approval Wan2.2-TI2V-5B smoke-test addendum — 2026-12-20

**Outcome:** after explicit owner approval of the Wan2.2-TI2V-5B feasibility smoke test, the approved **704×480, 49-frame** native-workflow test **FAILED with CUDA OOM during the first sampling step; no video was generated.** Production animation remains **NOT VERIFIED**. Recommendation for a subsequent 720p/121-frame test: **NO-GO**.

- Only the three approved ComfyUI-native files were downloaded, and they were stored outside Git.
- `ollama.service` was stopped during inference; `comfyui.service` remained running.
- No custom nodes were installed, no application code/configuration or Piper/Maya/narration defaults were changed, no 720p/121 run was attempted, and no weights, media, credentials, or logs were committed.

### Downloaded and verified weights (outside Git)

All three files were downloaded to `.part`, passed exact byte-size and `sha256sum` checks, then moved atomically to their final paths. Total: **18,144,966,705 bytes = 18.14 GB (16.90 GiB)**.

| File | Final ComfyUI path | Size (bytes) | SHA-256 | License metadata |
|---|---|---:|---|---|
| `wan2.2_ti2v_5B_fp16.safetensors` | `/home/mahi/ComfyUI/models/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors` | 9,999,658,848 | `456f901338bd9eadbded3828b819109a9b68e8a525ca5cf8d0049a69fcfeca1e` | Apache-2.0 |
| `wan2.2_vae.safetensors` | `/home/mahi/ComfyUI/models/vae/wan2.2_vae.safetensors` | 1,409,400,960 | `e40321bd36b9709991dae2530eb4ac303dd168276980d3e9bc4b6e2b75fed156` | Apache-2.0 |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | `/home/mahi/ComfyUI/models/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors` | 6,735,906,897 | `c3355d30191f1f066b26d93fba017ae9809dce6c627dda5f6a66eaa651204f68` | Apache-2.0 |

Official pinned sources:

- `Comfy-Org/Wan-2.2` commit `5df3a4a3ed0628002308022198249dbbbd045d09`: <https://huggingface.co/Comfy-Org/Wan-2.2/resolve/5df3a4a3ed0628002308022198249dbbbd045d09/split_files/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors> and <https://huggingface.co/Comfy-Org/Wan-2.2/resolve/5df3a4a3ed0628002308022198249dbbbd045d09/split_files/vae/wan2.2_vae.safetensors>.
- `Comfy-Org/Wan-2.1` commit `d6258323e18f14c60d37899da97ca555f3118259`: <https://huggingface.co/Comfy-Org/Wan-2.1/resolve/d6258323e18f14c60d37899da97ca555f3118259/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors>.
- Upstream reference `Wan-AI/Wan2.2-TI2V-5B` at repo SHA `921dbaf3f1674a56f47e83fb80a34bac8a8f203e` has model-card license metadata `apache-2.0`; no separate root `LICENSE` file was found in the upstream tree. Download metadata and license notices were recorded outside Git at `/home/mahi/horror/smoke-tests/wan22_ti2v_5b_480p49_20261220/logs/download_manifest.json` and `LICENSE_NOTICES.md`.

### Smoke-test setup and failure

- Native ComfyUI template `video_wan2_2_5B_ti2v.json`, exported to API format with only built-in nodes; input still `/home/mahi/ComfyUI/input/wan_smoke_input.png` (768×512 RGB, 660,665 bytes, SHA-256 `1a869305e8db127d2d83e11cccc8643978a415807f0d93076a3ea9fe2b7dfcef`).
- Parameters: 704×480, 49 frames, batch 1, 20 steps, CFG 5.0, `uni_pc`/`simple`, shift 8.0, FPS 24, seed `898471028164125`. Prompt ID `0ce15beb-9e10-4e8d-82e2-24afcc0e5b10` was accepted at `2026-12-20T17:59:09.476291Z` (HTTP 200, `node_errors: {}`).
- ComfyUI logged `Model storage policy: fast_disk=False` for all three files and DynamicVRAM staging of 1344 MB (VAE), 6419 MB (text encoder), and 9535 MB (diffusion model). Startup pinned memory was 23971 MB.
- At `17:59:26` UTC (approx. 17 s after prompt acceptance), during the first KSampler/UNet forward sampling step, ComfyUI raised `RuntimeError: HostBuffer.read_file_slice failed` (`comfy_aimdo/host_buffer.py:128`) followed by `torch.AcceleratorError: CUDA error: out of memory`, `Sticky error detected`, and `CUDA_ERROR_OUT_OF_MEMORY` from `cuStreamSynchronize`. ComfyUI logged `[ERROR] Got an OOM, unloading all loaded models.` and hit another sticky OOM during cleanup. PyTorch's memory summary reported 0 allocator OOMs and 864 MiB reserved, so the exact underlying cause (device allocation vs pinned host staging) was not conclusively isolated.
- The prompt worker thread crashed; the queue entry stayed stuck and `/history/<prompt_id>` remained empty until ComfyUI was restarted. Full journal: `/home/mahi/horror/smoke-tests/wan22_ti2v_5b_480p49_20261220/logs/comfyui_journal_run.log`.

### Measured resource use

Monitor sampled approx. every 1.2 s from `2026-12-20T17:58:59.968640Z` to `2026-12-20T18:09:52.004407Z` (671.26 s, 572 samples). No safety abort triggered (`aborted=false`; thresholds were available RAM below 4.0 GiB, swap growth of 256 MiB over 5 s, or 512 MiB over 10 s).

| Metric | Peak / minimum |
|---|---:|
| Available WSL RAM (minimum) | 9.235 GiB (9,915,744,256 bytes) |
| WSL memory used (peak) | 18.175 GiB (19,515,314,176 bytes) |
| ComfyUI `MemoryCurrent` (peak) | 17.735 GiB (19,042,639,872 bytes) |
| Swap used (maximum) | 3.4 MiB (3,530,752 bytes) |
| Swap delta, 5 s / 10 s (maximum) | 2.9 MiB / 3.1 MiB |
| GPU VRAM used (peak, `nvidia-smi`) | 10,647 MiB of 12,282 MiB |
| GPU utilization (peak) | 60% |
| GPU temperature (peak) | 66 °C |
| GPU power (peak) | 95.08 W |

### Output validation and recovery

- **No output video was generated.** No `wan_smoke*` file existed in `/home/mahi/ComfyUI/output`; therefore FFprobe, full-decode, frame-count, FPS/codec validation, and visual-quality review were **not performed and cannot be reported**.
- ComfyUI was restarted to clear the deadlocked prompt worker and sticky CUDA state: restart began 18:10:19 UTC, API ready 18:10:33 UTC, PID `265248`, active/running, queue and history empty, GPU usage returned to 194 MiB, WSL available RAM 26,323 MiB. `ollama.service` was restored at 18:10:42 UTC with no model loaded.
- Evidence remains outside Git under `/home/mahi/horror/smoke-tests/wan22_ti2v_5b_480p49_20261220/logs/`, including `download_manifest.json`, `LICENSE_NOTICES.md`, `download.log`, `monitor.jsonl`, `monitor_summary.json`, `comfyui_journal_run.log`, `post_restart_check.txt`, `final_state_after_test.txt`, and `failure_summary.md`.

### Recommendation after test

**NO-GO for a 720p (1280×704, 121-frame) test.** The lower-cost 704×480/49 smoke test failed with OOM during the first sampling step, and 720p/121 was not attempted. Production animation remains unverified; any retry, lower-memory configuration, or alternative model requires explicit owner approval.
