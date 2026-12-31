#!/usr/bin/env python3
"""Independent WAV reader used as a cross-check for bloodaudio output.

Development-only tooling (Python stdlib `wave`); never part of the bloodaudio
runtime. Usage:

    python3 reference/read_wav.py TONE.wav [--frames N] [--rate HZ] [--channels N]

Prints one JSON object describing what Python's `wave` module sees and exits
nonzero when expectations are not met.
"""

import argparse
import json
import sys
import wave


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--frames", type=int)
    parser.add_argument("--rate", type=int)
    parser.add_argument("--channels", type=int)
    args = parser.parse_args()

    with wave.open(args.path, "rb") as w:
        report = {
            "sample_rate": w.getframerate(),
            "channels": w.getnchannels(),
            "frames": w.getnframes(),
            "sample_width": w.getsampwidth(),
            "duration_seconds": w.getnframes() / w.getframerate(),
        }
        payload = w.readframes(w.getnframes())

    width = report["sample_width"]
    values = []
    for i in range(0, len(payload), width):
        chunk = payload[i : i + width]
        if width == 1:
            values.append((chunk[0] - 128) / 128.0)
        else:
            values.append(int.from_bytes(chunk, "little", signed=True) / 2 ** (8 * width - 1))

    peak = max((abs(v) for v in values), default=0.0)
    report["peak_normalized"] = peak
    report["nonzero_samples"] = sum(1 for v in values if v != 0)
    print(json.dumps(report))

    ok = True
    if args.frames is not None and report["frames"] != args.frames:
        print(f"FAIL: frames {report['frames']} != {args.frames}", file=sys.stderr)
        ok = False
    if args.rate is not None and report["sample_rate"] != args.rate:
        print(f"FAIL: rate {report['sample_rate']} != {args.rate}", file=sys.stderr)
        ok = False
    if args.channels is not None and report["channels"] != args.channels:
        print(f"FAIL: channels {report['channels']} != {args.channels}", file=sys.stderr)
        ok = False
    if report["nonzero_samples"] == 0:
        print("FAIL: payload is all zeros", file=sys.stderr)
        ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
