# bloodaudio

The general-purpose audio foundation for [Blood](https://github.com/anomalyco/blood):
a reusable native library for waveform representation, PCM conversion,
audio I/O, signal generation, elementary DSP, analysis and composition,
plus a thin CLI. Music, games, speech, scientific analysis and ML can use
the same primitives; no speech-specific assumptions leak into the core
types.

## Status

v0.1.0 is implemented and tested. This development worktree also includes
unreleased M2 spectral DSP functionality; it is not a release or an ABI
compatibility promise. What works is described here and in
`docs/api-reference.md`; deferred features are listed under Limitations and in
`docs/roadmap.md`.

- Verified platform/toolchain: Linux x86_64 (NixOS 26.05, WSL2) with Blood
  0.0.28 (`#de7e0ab5`). Other platforms are untested goals.
- 99 native tests, CLI contract tests executing the real binary, a
  committed conformance fixture corpus, and Nix `flake check` in CI.
- Numerical contracts with measured resampler response:
  `docs/numerical-contracts.md`. Benchmarks: `benchmarks/RESULTS.md`.

## Features

- Owned audio buffers with enforced invariants (interleaved f32, checked
  arithmetic, typed errors, no unchecked mutation).
- PCM conversion for little-endian U8/I16/I24/I32 and IEEE F32/F64 with
  documented rounding and clipping policy.
- RIFF/WAVE read/write: PCM 8/16/24/32 and IEEE float 32/64, bounded
  parsing, malformed input safely rejected, atomic writes.
- Signal generation: silence, sine, square, triangle, sawtooth (naive,
  aliasing documented).
- Buffer/channel ops: slice, concat, pad, reverse, extract, mean downmix,
  mono/stereo conversion, track assembly.
- Gain (linear/dB/clip/peak normalize) and analysis (peak, dBFS, RMS,
  energy, zero-crossing rate).
- Radix-2 complex and real FFT/IFFT with reusable twiddle plans, for powers of
  two from 1 through 1,048,576. Retain plans for repeated transforms.
- Symmetric and periodic rectangular, Hann, Hamming and Blackman windows;
  channel-independent STFT/ISTFT with weighted overlap-add reconstruction.
- Magnitude, power, phase, one-sided amplitude/power, explicit-reference dB,
  and one-sided periodogram PSD helpers.
- Band-limited offline resampling (windowed sinc, anti-aliasing) with
  measured response criteria.
- Mixing: sum, fades, crossfade. No hidden limiters.

## Quickstart

```sh
nix develop            # Blood compiler + Python dev tooling
blood test             # native test suite (run from the repository root)
blood check && blood lint
bash tests/integration/cli_smoke.sh   # CLI contract tests (builds the binary)
```

Without Nix, install Blood 0.0.28 (see `docs/toolchain.md`) and run the
same commands.

## CLI

```sh
bloodaudio --help
bloodaudio --version
bloodaudio generate sine --frequency 440 --duration 2 --sample-rate 24000 --amplitude 0.5 --output tone.wav
bloodaudio info tone.wav --json
bloodaudio analyze tone.wav --json
bloodaudio convert tone.wav --sample-rate 48000 --channels 1 --format pcm16 --output out.wav
bloodaudio gain tone.wav --db 3 --output louder.wav
bloodaudio concat tone.wav louder.wav --output chapter.wav
```

`convert` order is always decode, explicit channel conversion, explicit
resample, encode; omitted flags cause no implicit transformation. Exit
codes: 0 success, 2 usage, 1 processing failure. JSON goes to stdout,
errors to stderr. Existing outputs are refused unless `--force`; input and
output must differ. Build it with `nix build` (or
`blood build bloodaudio.cli.main`).

## Library API

Blood has no import statements; declare `deps: [Dep { name: "bloodaudio" }]`
and use full dotted paths (runnable example:
`blood run bloodaudio.examples.main -- out.wav`):

```text
let tone = bloodaudio.signal.sine(440.0, 2.0, 24000, 0.5, 0.0)?
let speech = bloodaudio.read("speech.wav")?
let mono = bloodaudio.channels.to_mono(speech)?
let converted = bloodaudio.resample.resample(mono, 24000, bloodaudio.resample.ResampleOptions.new())?
let output = bloodaudio.buffer.concat([tone, converted])?
bloodaudio.write("output.wav", output, bloodaudio.wav.WriteOptions.new())?
```

Full signatures, units, ownership, errors and complexity:
`docs/api-reference.md`.

## Limitations (current worktree)

- Full-buffer memory model: whole signals live in memory; real-time safety
  is not guaranteed; resampling is offline only.
- Compressed codecs, RF64/RIFX, WAVE_FORMAT_EXTENSIBLE, device I/O,
  playback/recording, streaming DSP, LUFS/true peak, VAD, pitch
  tracking, time stretching, audio graphs, multichannel speaker mapping,
  SIMD kernels and Python bindings are NOT implemented. See
  `docs/roadmap.md`.
- I32/F64 round trips are not bit-exact (canonical storage is f32).
- Square/triangle/sawtooth are naive (aliasing near Nyquist is expected).
- Verified on Linux x86_64 only.
- Allocation failure is a runtime trap (documented in
  `docs/decisions/0001-toolchain.md`); the WAV reader bounds untrusted
  input before allocating.

## License

MIT (see `LICENSE`). Owner decision (2026-12-31): MIT is kept; the
implementation brief's proposed Apache-2.0 was reviewed and not adopted.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the contributor workflow and [SECURITY.md](SECURITY.md) for security reporting.

- Build/test: `blood test`, `blood check`, `blood lint` from the repository
  root; `bash tests/integration/cli_smoke.sh` for the CLI; `nix flake check`
  for the full gate. Invariants, fixture policy and provenance rules are in
  `AGENTS.md`.
- Fixtures are synthetic and generated only by
  `python3 reference/generate_fixtures.py` (never by hand); commit the
  regenerated corpus plus `manifest.json` together.
- Every fixed bug gets a minimal regression fixture or test.
- Do not add placeholder APIs for unimplemented features.
