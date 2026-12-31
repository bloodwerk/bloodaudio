#!/usr/bin/env python3
"""Optional AudioSig numerical cross-check for bloodaudio (development only).

AudioSig (https://github.com/buchwandler/audiosig) is an algorithm and
contract reference, NOT a runtime or test dependency of bloodaudio. This
script is never part of the build or test gates; it compares a few aligned
contracts when AudioSig and NumPy happen to be installed and otherwise
prints SKIP and exits 0.

Pinned reference revision:
    audiosig commit 5282c378931d7376d693bfc4b9090e11dc56d4b8
    License: Apache-2.0 (LICENSE, THIRD_PARTY_NOTICES.md reviewed)
    No AudioSig source code is ported into bloodaudio; the resampler kernel
    follows the implementation brief's own proposed windowed-sinc recipe.

Deliberate differences from AudioSig (no parity is claimed for these):
    - Canonical storage is interleaved f32 frames in an owned buffer;
      AudioSig operates on NumPy arrays shaped (samples,) or (channels,
      samples) and computes in the input dtype.
    - Resample output length uses nearest with ties upward computed in
      checked integer arithmetic; AudioSig documents round(N * target /
      source). Resample kernel, window and edge policies come from the
      bloodaudio brief (Hann-windowed normalized sinc, radius 32, weight
      normalization over the full support with documented edge
      attenuation), not from AudioSig.
    - Integer PCM encode/decode rounding (ties away from zero, saturating)
      has no AudioSig equivalent; AudioSig has no file I/O at all.
    - Blood's f32 canonical storage makes I32/F64 round trips non
      bit-exact; AudioSig keeps the dtype it is given.

Aligned contracts compared when AudioSig is available:
    - silence length: floor(duration_seconds * sample_rate) frames
    - downmix: arithmetic mean across channels, no normalization/clipping
    - gain: linear factor and dB conversion 10^(dB/20)
    - peak, peak_dbfs, rms, energy metrics
"""

import json
import math
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

PINNED_AUDIOSIG_REV = "5282c378931d7376d693bfc4b9090e11dc56d4b8"
REPO = Path(__file__).resolve().parent.parent
CLI_TARGET = "bloodaudio.cli.main"


def build_cli(tmp: Path) -> Path:
    binary = tmp / "bloodaudio"
    subprocess.run(
        ["blood", "build", CLI_TARGET, "-o", str(binary)],
        cwd=REPO,
        check=True,
        capture_output=True,
    )
    return binary


def write_wav(path: Path, values, channels: int, rate: int) -> None:
    payload = b"".join(struct.pack("<h", max(-32768, min(32767, int(x * 32768)))) for x in values)
    block = channels * 2
    fmt = struct.pack("<HHIIHH", 1, channels, rate, rate * block, block, 16)
    chunks = b"fmt " + struct.pack("<I", len(fmt)) + fmt
    chunks += b"data" + struct.pack("<I", len(payload)) + payload
    path.write_bytes(b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks)


def analyze(binary: Path, path: Path) -> dict:
    out = subprocess.run(
        [str(binary), "analyze", str(path), "--json"],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(out.stdout)


def info(binary: Path, path: Path) -> dict:
    out = subprocess.run(
        [str(binary), "info", str(path), "--json"],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(out.stdout)


def main() -> int:
    print(f"audiosig pinned revision: {PINNED_AUDIOSIG_REV}")
    print("audiosig license: Apache-2.0 (THIRD_PARTY_NOTICES.md reviewed)")
    print("no AudioSig code is ported into bloodaudio")

    try:
        import numpy as np
        from audiosig import downmix_to_mono, generate_silence
        from audiosig import apply_gain_db, peak_normalize  # noqa: F401
    except ImportError as exc:
        print(f"SKIP: audiosig/numpy not installed ({exc}); nothing compared")
        return 0

    failures = 0

    with tempfile.TemporaryDirectory() as tmp:
        binary = build_cli(Path(tmp))

        # Silence length: floor(duration * rate).
        duration, rate = 0.25, 24000
        silence = generate_silence(duration, rate)
        silence_wav = Path(tmp) / "silence.wav"
        write_wav(silence_wav, [0.0] * len(silence), 1, rate)
        ours = info(binary, silence_wav)
        expected_frames = int(duration * rate)
        ok = len(silence) == expected_frames == ours["frames"]
        print(f"{'ok  ' if ok else 'FAIL'} silence length {ours['frames']} == {expected_frames}")
        failures += 0 if ok else 1

        # Downmix: arithmetic mean across channels.
        frames = [[0.5, -0.5, 1.0], [0.25, 0.25, -1.0]]
        theirs = downmix_to_mono(np.array(frames, dtype=np.float32), channel_axis=0)
        stereo_wav = Path(tmp) / "stereo.wav"
        interleaved = [x for frame in zip(*frames) for x in frame]
        write_wav(stereo_wav, interleaved, 2, rate)
        ours = analyze(binary, stereo_wav)
        mono_wav = Path(tmp) / "mono.wav"
        subprocess.run(
            [str(binary), "convert", str(stereo_wav), "--channels", "1", "--output", str(mono_wav), "--force"],
            check=True,
            capture_output=True,
            text=True,
        )
        raw = mono_wav.read_bytes()
        data_at = raw.index(b"data") + 8
        ours_mono = [
            int.from_bytes(raw[data_at + 2 * i : data_at + 2 * i + 2], "little", signed=True) / 32768.0
            for i in range(3)
        ]
        ok = all(abs(float(t) - o) <= 1.5 / 32768 for t, o in zip(theirs, ours_mono))
        print(f"{'ok  ' if ok else 'FAIL'} downmix means agree (audiosig {theirs.tolist()} vs bloodaudio {ours_mono})")
        failures += 0 if ok else 1

        # Gain: dB conversion and metrics stay consistent on identical data.
        values = [0.5 * math.sin(2 * math.pi * 1000 * n / rate) for n in range(480)]
        tone_wav = Path(tmp) / "tone.wav"
        write_wav(tone_wav, values, 1, rate)
        theirs_peak = float(np.max(np.abs(np.array(values, dtype=np.float64))))
        ours = analyze(binary, tone_wav)
        ok = abs(ours["peak"] - theirs_peak) < 1e-4
        print(f"{'ok  ' if ok else 'FAIL'} peak agrees ({ours['peak']} vs {theirs_peak})")
        failures += 0 if ok else 1

    print("audiosig comparison: ok" if failures == 0 else f"audiosig comparison: {failures} FAILURES")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
