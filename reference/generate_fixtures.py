#!/usr/bin/env python3
"""Deterministic synthetic WAV fixture generator for bloodaudio tests.

Development-only tooling (Python standard library); never part of the
bloodaudio runtime. Generates the committed conformance corpus in
tests/fixtures/ plus manifest.json with generation parameters, expected
values, tolerances and SHA-256 hashes.

Regeneration is a separate explicit command:

    python3 reference/generate_fixtures.py            # write fixtures
    python3 reference/generate_fixtures.py --check    # verify committed bytes

All data is synthetic (ramps, silence, hand-built structures); no
copyrighted recordings are used. Integer quantization matches the
bloodaudio contract: value * 2^(bits-1), ties away from zero, saturating,
with +128 bias after signed quantization for U8.
"""

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"

RATE = 8000
FRAMES = 100


def ramp_value(n: int) -> float:
    return ((n % 50) - 25) / 25.0 * 0.8


def quantize(x: float, scale: float, lo: int, hi: int) -> int:
    v = x * scale
    r = math.floor(v + 0.5) if v >= 0 else math.ceil(v - 0.5)  # ties away from zero
    return max(lo, min(hi, int(r)))


def encode_samples(values, bits: int) -> bytes:
    out = bytearray()
    for x in values:
        if bits == 8:
            out.append(quantize(x, 128.0, -128, 127) + 128)
        elif bits == 16:
            out += struct.pack("<h", quantize(x, 32768.0, -32768, 32767))
        elif bits == 24:
            v = quantize(x, 8388608.0, -8388608, 8388607) & 0xFFFFFF
            out += struct.pack("<I", v)[:3]
        elif bits == 32:
            out += struct.pack("<i", quantize(x, 2147483648.0, -2147483648, 2147483647))
        else:
            raise ValueError(bits)
    return bytes(out)


def wav_pcm(payload: bytes, channels: int, bits: int, rate: int = RATE, tag: int = 1) -> bytes:
    block_align = channels * bits // 8
    byte_rate = rate * block_align
    fmt = struct.pack("<HHIIHH", tag, channels, rate, byte_rate, block_align, bits)
    chunks = b"fmt " + struct.pack("<I", len(fmt)) + fmt
    chunks += b"data" + struct.pack("<I", len(payload)) + payload
    if len(payload) % 2:
        chunks += b"\x00"
    return b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks


def wav_float(payload: bytes, channels: int, bits: int, rate: int = RATE) -> bytes:
    block_align = channels * bits // 8
    byte_rate = rate * block_align
    fmt = struct.pack("<HHIIHH", 3, channels, rate, byte_rate, block_align, bits)
    chunks = b"fmt " + struct.pack("<I", len(fmt)) + fmt
    chunks += b"fact" + struct.pack("<II", 4, len(payload) // block_align)
    chunks += b"data" + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks


def build_fixtures():
    ramp = [ramp_value(n) for n in range(FRAMES)]
    files = {}
    expected = {}

    for name, bits in [("ramp_u8", 8), ("ramp_i16", 16), ("ramp_i24", 24), ("ramp_i32", 32)]:
        files[f"{name}.wav"] = wav_pcm(encode_samples(ramp, bits), 1, bits)
        expected[f"{name}.wav"] = {
            "sample_rate": RATE,
            "channels": 1,
            "frames": FRAMES,
            "tolerance": 1.5 / 2 ** (bits - 1),
        }

    for name, bits, pack in [("ramp_f32", 32, "<f"), ("ramp_f64", 64, "<d")]:
        payload = b"".join(struct.pack(pack, x) for x in ramp)
        files[f"{name}.wav"] = wav_float(payload, 1, bits)
        expected[f"{name}.wav"] = {
            "sample_rate": RATE,
            "channels": 1,
            "frames": FRAMES,
            "tolerance": 0.0,
        }

    silence = encode_samples([0.0] * 8, 16) * 2  # two channels interleaved zeros
    files["silence_stereo.wav"] = wav_pcm(silence, 2, 16)
    expected["silence_stereo.wav"] = {
        "sample_rate": RATE,
        "channels": 2,
        "frames": 8,
        "tolerance": 0.0,
    }

    odd = encode_samples([ramp_value(n) for n in range(3)], 8)
    files["odd_u8.wav"] = wav_pcm(odd, 1, 8)
    expected["odd_u8.wav"] = {
        "sample_rate": RATE,
        "channels": 1,
        "frames": 3,
        "tolerance": 1.5 / 128,
    }

    # Deterministic malformed corpus (must all fail to decode).
    good = wav_pcm(encode_samples([0.0, 0.5], 16), 1, 16)
    files["mal_truncated_header.wav"] = good[:12]
    files["mal_truncated_payload.wav"] = good[:-1]

    files["mal_bad_align.wav"] = wav_pcm(b"\x00\x00\x00", 1, 16)

    fmt16 = struct.pack("<HHIIHH", 1, 1, RATE, RATE * 2, 2, 16)
    fmt_bad_align = struct.pack("<HHIIHH", 1, 1, RATE, RATE * 2, 4, 16)
    data = b"data" + struct.pack("<I", 2) + b"\x00\x00"
    body = b"fmt " + struct.pack("<I", len(fmt_bad_align)) + fmt_bad_align + data
    files["mal_bad_block_align.wav"] = b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WAVE" + body

    dup_fmt = b"fmt " + struct.pack("<I", len(fmt16)) + fmt16
    dup = dup_fmt + dup_fmt + data
    files["mal_duplicate_fmt.wav"] = b"RIFF" + struct.pack("<I", 4 + len(dup)) + b"WAVE" + dup

    adpcm_fmt = struct.pack("<HHIIHH", 2, 1, RATE, 82, 64, 4)
    adpcm_body = b"fmt " + struct.pack("<I", len(adpcm_fmt)) + adpcm_fmt + data
    files["mal_adpcm_tag.wav"] = b"RIFF" + struct.pack("<I", 4 + len(adpcm_body)) + b"WAVE" + adpcm_body

    ext_fmt = struct.pack("<HHIIHH", 0xFFFE, 1, RATE, RATE * 2, 2, 16)
    ext_body = b"fmt " + struct.pack("<I", len(ext_fmt)) + ext_fmt + data
    files["mal_extensible_tag.wav"] = b"RIFF" + struct.pack("<I", 4 + len(ext_body)) + b"WAVE" + ext_body

    nan_fmt = struct.pack("<HHIIHH", 3, 1, RATE, RATE * 4, 4, 32)
    nan_data = b"data" + struct.pack("<I", 4) + struct.pack("<I", 0x7FC00000)
    nan_body = b"fmt " + struct.pack("<I", len(nan_fmt)) + nan_fmt + nan_data
    files["mal_nonfinite_f32.wav"] = b"RIFF" + struct.pack("<I", 4 + len(nan_body)) + b"WAVE" + nan_body

    for name in files:
        if name.startswith("mal_"):
            expected[name] = {"must_fail": True}

    return files, expected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="verify committed fixtures match regeneration")
    args = parser.parse_args()

    files, expected = build_fixtures()
    manifest = {
        "provenance": {
            "generator": "reference/generate_fixtures.py",
            "command": "python3 reference/generate_fixtures.py",
            "note": "synthetic data only; no copyrighted recordings",
            "quantization": "value * 2^(bits-1), ties away from zero, saturating, U8 +128 bias",
        },
        "files": {},
    }
    for name in sorted(files):
        payload = files[name]
        manifest["files"][name] = {
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
            **expected[name],
        }

    if args.check:
        ok = True
        manifest_path = FIXTURES / "manifest.json"
        if not manifest_path.exists():
            print("FAIL manifest.json missing", file=sys.stderr)
            return 1
        committed = json.loads(manifest_path.read_text())
        for name, meta in manifest["files"].items():
            path = FIXTURES / name
            if not path.exists():
                print(f"FAIL missing fixture {name}", file=sys.stderr)
                ok = False
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != meta["sha256"]:
                print(f"FAIL hash mismatch {name}", file=sys.stderr)
                ok = False
        if committed["files"] != manifest["files"]:
            print("FAIL manifest.json differs from regeneration", file=sys.stderr)
            ok = False
        print("fixtures ok" if ok else "fixtures FAILED")
        return 0 if ok else 1

    FIXTURES.mkdir(parents=True, exist_ok=True)
    for name, payload in files.items():
        (FIXTURES / name).write_bytes(payload)
    (FIXTURES / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"wrote {len(files)} fixtures to {FIXTURES}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
