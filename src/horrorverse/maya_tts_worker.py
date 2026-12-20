"""Generate one narration WAV with Maya 2 Native; run with the Maya venv Python."""
from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize one Hindi narration segment with Maya 2 Native")
    parser.add_argument("--model", required=True)
    parser.add_argument("--voice", default="Vasant")
    parser.add_argument("--lang", default="hi")
    parser.add_argument("--max-seats", type=int, default=1)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    text = sys.stdin.read().strip()
    if not text:
        print("Narration text cannot be empty", file=sys.stderr)
        return 2

    try:
        import soundfile as sf
        import torch
        from maya3 import Maya3TTS
    except Exception as exc:  # noqa: BLE001 - worker CLI boundary
        print(f"Could not import Maya 2 Native dependencies: {exc}", file=sys.stderr)
        return 1

    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    tts = None
    try:
        tts = Maya3TTS.from_pretrained(args.model, max_seats=args.max_seats)
        load_seconds = time.perf_counter() - started
        generate_started = time.perf_counter()
        audio = tts.generate(
            text,
            lang=args.lang,
            voice=args.voice,
            normalize=True,
        )
        generate_seconds = time.perf_counter() - generate_started
        args.output.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(args.output), audio, 24000, subtype="PCM_16")
    except Exception as exc:  # noqa: BLE001 - worker CLI boundary
        print(f"Maya synthesis failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if tts is not None:
            with contextlib.suppress(Exception):
                tts.close()

    samples = len(audio)
    duration = samples / 24000.0
    metrics = {
        "provider": "maya",
        "model": args.model,
        "voice": args.voice,
        "language": args.lang,
        "sample_rate": 24000,
        "channels": 1,
        "duration_seconds": round(duration, 3),
        "load_seconds": round(load_seconds, 2),
        "generation_seconds": round(generate_seconds, 2),
        "peak_allocated_mb": round(torch.cuda.max_memory_allocated() / 1e6, 1),
        "peak_reserved_mb": round(torch.cuda.max_memory_reserved() / 1e6, 1),
    }
    print(json.dumps(metrics, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
