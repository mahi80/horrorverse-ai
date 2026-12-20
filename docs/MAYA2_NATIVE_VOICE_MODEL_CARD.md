# Maya 2 Native Hindi Narration Voice Model Card

**Model:** Maya 2 Native (package/identifier `maya3`, Hugging Face `maya-research/maya2-native`, Release 1.0)
**Repository:** <https://github.com/MayaResearch/maya2-native> (cloned at commit `c6b376868e268551d065c4206193e96257bef4a1`)
**Evaluation host:** kavyansh WSL (Ubuntu, NVIDIA RTX 4080 Laptop, 12 GB VRAM class, 12,282 MiB reported)

**Status:** evaluation candidate and optional replaceable provider in HORRORVERSE AI. **Piper remains the production default** (`TTS_PROVIDER=piper`) until human listening review and an explicit owner decision switch the pipeline. No model weights, generated WAV/M4A files, logs, or credentials are committed to Git.

## What the model provides

- Multilingual Indian-language TTS plus English; Hindi (`hi`) is supported and both selected narrator voices—**Vasant** and **Malini**—have Hindi in their trained-language coverage.
- 24 kHz, mono speech; 20 built-in synthetic voice personas; zero-shot/cross-lingual cloning is available upstream but is not used by HORRORVERSE.
- 2.50B parameters, approximately 5.0 GB BF16 weights. Weights, the Mimi codec and the ECAPA speaker encoder download from Hugging Face on first use.
- Official built-in voice metadata (`voices/voices.json`): **Vasant** is described as “Mature male voice, steady narrator”; **Malini** is described as “Mature female voice, steady narrator”. Prompts are sent as `voice="Vasant"` / `voice="Malini"` with `lang="hi"` and `normalize=True`; the voice name is not added to the narration text.
- Upstream limitations: very short turns can drift; code-mixed English inside Indic text varies; URLs, symbols, dates and long digit strings are harder; emotion tags are best-effort; sampled output can loop or drift; the model adds no audio watermark; built-in voices are synthetic personas and must not be presented as real people.

## Isolation and runtime footprint on kavyansh

- Maya is installed in its own virtual environment: `/home/mahi/maya3-venv` (Python 3.12; `maya3==0.1.0`, `torch==2.8.0+cu128`, `torchaudio==2.8.0+cu128`, `transformers==5.6.2`, `speechbrain==1.1.2`, `soundfile==0.14.0`). The existing Piper environment `/home/mahi/piper/.venv` and the HORRORVERSE application `.venv` were not modified for Maya.
- Model source checkout: `/home/mahi/maya2-native`; Hugging Face cache is under `/home/mahi/.cache/huggingface` (outside Git).
- Official hardware reference (1 seat, `max_seats=1`): ~7.7 GB steady and ~9.2 GB loading peak plus about 0.5 GB CUDA context; the 12 GB GPU fits consistent with the documented 12 GB guidance for 1–4 seats, but Maya must not run concurrently with Ollama Qwen 2.5 14B or ComfyUI GPU work.
- The HORRORVERSE adapter runs Maya in a short-lived isolated subprocess (the Maya venv Python plus [maya_tts_worker.py](../src/horrorverse/maya_tts_worker.py)) and the process exits after each scene synthesis, releasing GPU memory before another local workload runs. Before Maya runs on kavyansh, unload Ollama (`keep_alive: 0`) and stop ComfyUI or otherwise ensure the GPU is idle; do not overlap GPU inference.

### HORRORVERSE integration

- Added `MayaTTSProvider` in [tts.py](../src/horrorverse/tts.py), selectable via `TTS_PROVIDER=maya`; Piper remains default and unchanged as fallback.
- New settings in [config.py](../src/horrorverse/config.py): `TTS_PROVIDER=piper`, `MAYA_PYTHON_EXECUTABLE`, `MAYA_MODEL_ID=maya-research/maya2-native`, `MAYA_DEFAULT_VOICE=Vasant`, `MAYA_LANGUAGE=hi`, `MAYA_MAX_SEATS=1`, `MAYA_TIMEOUT_SECONDS=900`, optional `MAYA_WORKER_SCRIPT`.
- Existing `render_story_narration` scene timing, per-scene WAV output, FFmpeg `mix_scene_audio` compatibility, project narration asset persistence and approval gates are preserved. Requests accept optional `voice` selection (`Vasant` or `Malini`); the provider also accepts a per-call `voice` override to prepare for future per-character casting.
- API visibility: `POST /api/v1/voice/preview`, `POST /api/v1/voice/render-story` and `POST /api/v1/projects/{project_id}/voice/render-narration` use the selected provider; `/api/v1/diagnostics/local-runtime` reports Maya readiness without exposing local paths. The worker validates text length, voice/model/language arguments, timeouts, process failures and RIFF/WAV output; it never uses a shell.
- Existing Piper integration and tests remain intact. Maya runtime is not required in the HORRORVERSE app venv.

## Hindi horror narration samples and measured evidence

**Sample text (same for both voices):**

> पुरानी हवेली के अंधेरे कमरे में हर रात ठीक बारह बजे किसी के रोने की आवाज़ आती थी। कल्याणी जब भी खिड़की के पास जाती, वह आवाज़ और करीब लगती। उसे लगता था कि कोई उसका नाम पुकार रहा है, और यह भी कि वह चीज़ अब उसके बहुत पास आ चुकी है।

- Sample script: `/home/mahi/maya-work/maya_sample.py` (seed `1234`, `max_seats=1`, `normalize=True`), run on kavyansh with GPU idle (Ollama unloaded, ComfyUI stopped).
- Output files (outside Git): `/home/mahi/maya-work/samples/vasant-hindi-horror.wav` and `/home/mahi/maya-work/samples/malini-hindi-horror.wav`.
- Peak GPU memory was sampled externally every 200 ms (`nvidia-smi memory.used`) into `/home/mahi/maya-work/samples/gpu-samples.log`; the script also records `torch.cuda.max_memory_allocated()` / `max_memory_reserved()`.

**Measured on 2026-12-20** (kavyansh: NVIDIA GeForce RTX 4080 Laptop GPU, 12,282 MiB VRAM; Ollama model unloaded and ComfyUI stopped so Maya ran alone). The text is 228 characters; both runs used `seed=1234`, `max_seats=1`, `normalize=True`.

| Metric | Vasant (male) | Malini (female) | Piper `hi_IN-pratham-medium` baseline |
|---|---|---|---|
| Output file (outside Git) | `/home/mahi/maya-work/samples/vasant-hindi-horror.wav` | `/home/mahi/maya-work/samples/malini-hindi-horror.wav` | `/home/mahi/maya-work/samples/piper-hindi-horror.wav` |
| Container / codec | RIFF/WAV, PCM signed 16-bit little-endian | RIFF/WAV, PCM signed 16-bit little-endian | RIFF/WAV, PCM signed 16-bit little-endian |
| Sample rate / channels | 24,000 Hz / mono | 24,000 Hz / mono | 22,050 Hz / mono |
| File size | 752,684 bytes | 821,804 bytes | 687,660 bytes |
| Audio duration | 15.68 s | 17.12 s | 15.592 s |
| Model load / process startup | 314.86 s (cold first run: one-time kernel/codec compilation plus model/engine/voice setup) | 29.39 s (warm; still prepares all built-in named voices in the upstream Python loader) | n/a (local CPU CLI) |
| Generation time | 84.21 s (cold first run) | 4.56 s (warm) | 1.112 s |
| Real-time factor (generation / audio) | 5.371 (cold) | 0.266 (warm) | 0.071 |
| Peak GPU memory (PyTorch allocated / reserved) | 9,214.8 MiB / 9,556.7 MiB | 9,214.8 MiB / 9,556.7 MiB | CPU only |
| Peak GPU memory (external `nvidia-smi memory.used`) | 9,233 MiB | 9,233 MiB | n/a |
| GPU after process exit | 10 MiB idle (process exits release VRAM) | 10 MiB idle | n/a |
| Peak / RMS level | −7.94 dBFS / −24.0 dBFS | −9.73 dBFS / −24.97 dBFS | −0.0 dBFS / −15.1 dBFS |
| Crest factor / active RMS dynamic range | 16.06 dB / 26.34 dB | 15.24 dB / 27.79 dB | 15.09 dB / 23.18 dB |
| Silence ratio / clipped ratio | 0.182 / 0.0 | 0.143 / 0.0 | 0.116 / 0.000009 |
| Median F0 (mean) | **134.2 Hz** (139.6 Hz) | **197.1 Hz** (201.9 Hz) | **108.2 Hz** (111.0 Hz) |
| F0 p10–p90 | 98.1–188.9 Hz | 146.1–268.4 Hz | 91.2–127.9 Hz |
| F0 std / p10–p90 range | 35.3 Hz / 11.34 semitones | 47.3 Hz / 10.52 semitones | 25.0 Hz / 5.86 semitones |
| Voiced-frame fraction | 0.602 | 0.626 | 0.614 |
| Median spectral centroid | 857.3 Hz | 1,216.5 Hz | 1,228.5 Hz |

Notes on timing: Vasant was the first-ever Maya generation in this environment, so its 314.86 s load and 84.21 s generation include one-time Triton/kernel and engine warmup work cached on disk; Malini's run immediately afterward is the steady-state figure. Each HORRORVERSE API scene call launches a fresh isolated subprocess, so the warm 29.39 s setup applies per scene (it includes preparing every upstream built-in voice). Maya synthesis itself is 0.266× real time after that setup.

### Objective reading and human-review boundary

- **Voice differentiation is clear objectively:** Malini's median F0 is 62.9 Hz higher than Vasant's, and Vasant has a lower spectral centroid (857 Hz vs 1,217 Hz), consistent with a darker male timbre. Both samples contain non-silent speech, no clipped samples, natural pause/silence proportions, and substantial pitch movement (about 10–11 semitone p10–p90 range).
- **Vasant is not objectively lower-pitched than the existing Piper baseline:** the same Hindi text measured a 108.2 Hz median F0 for `hi_IN-pratham-medium` versus 134.2 Hz for Vasant. Vasant's measured pitch sits in a typical mature male range rather than an exceptionally deep/bass register; it is darker in spectral centroid and more varied in pitch than Piper, but the claim “genuinely deep” is not supported by the pitch measurement alone and must be decided by listening. Malini's 197.1 Hz median is in a mature female range.
- **Pronunciation and cinematic expressiveness are not proven by these measurements:** F0, dynamics and centroid are objective proxies only. Automated analysis cannot confirm Hindi vowel/consonant accuracy, emotional delivery, cinematic feel, or whether either sample loops/drifts. Human listening review of both WAVs—and of the rendered project 9 narration—is the remaining gate before recommending Maya as the production default.
- **Live HORRORVERSE API acceptance (temporary Maya override, 2026-12-20):** diagnostics reported `selected_tts_provider=maya` and `maya.status=ready`; `POST /api/v1/voice/preview` with `voice=Malini` returned HTTP 200 in 29.34 s (24 kHz mono PCM16 WAV, 5.12 s, 245,804 bytes). `POST /api/v1/projects/9/voice/render-narration` with `voice=Vasant` returned HTTP 201 in 117.41 s for all four approved story scenes; the persisted narration asset id 7 (`projects/9/assets/narration-v002-86c9ad38.m4a`, source `local_maya`, pending review) is AAC mono 24 kHz, 210.0 s, 322,839 bytes, SHA-256 `f0004bf600457d40751c60403d649d4b2f8666dca250211ea7925a1463f8b516`. Its four scene WAVs are 24 kHz mono PCM16, 6.00/4.56/7.52/4.16 s; FFmpeg detected speech at 0, 60.005, 105.005 and 150.005 s, matching the 60/45/45/60-second scene timeline; full AAC decode returned 0 (`mean_volume −34.3 dB`, `max_volume −7.2 dB`). The media endpoint returned the same SHA-256 after an API restart. The temporary override was then removed: diagnostics returned `selected_tts_provider=piper`, Piper remained `ready`, Maya reported `not_configured`, and a Piper preview returned HTTP 200 in 0.81 s. The Maya narration asset remains pending human review and has not replaced the approved Piper asset. **Piper remains the production default.**

**Human listening review is still required** before any production default change: automated measurements and the model author's benchmark cannot establish that Vasant sounds sufficiently deep or that either voice is natural/cinematic for HORRORVERSE's horror tone. The samples are retained on kavyansh for that review.

## License and commercial-use assessment

| Item | License | Commercial-use implication / attribution |
|---|---|---|
| Maya 2 Native model weights | Apache-2.0 (per Hugging Face model card license metadata; verified 2026-12-20) | Permits commercial use and modification under Apache-2.0 terms. Preserve copyright/license notices, include the Apache-2.0 license text when redistributing, and state significant changes. Do not imply endorsement. |
| Maya 2 Native inference engine (`maya3`) | Apache-2.0 (repository `LICENSE`) | Same Apache-2.0 obligations for code redistribution. |
| Qwen3-1.7B-Base backbone (upstream of Maya) | Apache-2.0 | Preserve notices/attribution; commercial use permitted under Apache-2.0. |
| Kyutai Mimi audio codec | CC-BY-4.0 | Attribution required (Kyutai / Mimi); commercial use permitted with attribution. |
| SpeechBrain ECAPA-TDNN speaker encoder | Apache-2.0 | Preserve notices/attribution; commercial use permitted under Apache-2.0. |
| Built-in voices (Vasant, Malini, others) | Released as part of the Apache-2.0 checkpoint; described by Maya Research as synthetic personas | No voice-cloning consent issue for built-in personas, but do not present personas as real people; disclose synthetic speech (the model has no audio watermark). Cloning real voices requires permission and is not used here. |
| Piper `hi_IN-pratham-medium` | CC-BY-NC-SA 4.0 | Non-commercial and share-alike; **not suitable for monetized YouTube/commercial production** without separately obtained rights. Keep only as a migration/fallback voice for development until replaced by a commercially usable voice. |

**Current conclusion:** Maya 2 Native's weights, inference engine and listed upstream components are compatible with commercial use if Apache-2.0 and CC-BY-4.0 attribution/notice obligations are met. This is an engineering license review, not legal advice; retain the upstream license texts and notices with any distributed model/runtime, and review final legal requirements before monetized publishing.

**Suggested attribution/credit for published episodes (when Maya narration is used):**

> Hindi narration synthesized with Maya 2 Native (Maya Research, 2026, Release 1.0; Apache-2.0). Maya 2 Native builds on Qwen3-1.7B-Base (Apache-2.0), Kyutai Mimi (CC-BY-4.0), and SpeechBrain ECAPA-TDNN (Apache-2.0). Synthetic voice narration; no real person is impersonated.

**Responsible-use obligations:** disclose synthetic speech to listeners where appropriate; do not clone voices without consent; do not impersonate real people; do not use the model for fraud, harassment, non-consensual content, disinformation, or defeating voice authentication. See upstream SECURITY guidance.

## Citation

Maya 2 Native (Maya Research, 2026, Release 1.0), <https://huggingface.co/maya-research/maya2-native>.
