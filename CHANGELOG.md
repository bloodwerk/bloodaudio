# Changelog

All notable implemented changes to this project are recorded here. This
file lists actual implemented work only; planned work lives in
`docs/roadmap.md`.

## Unreleased

### Added

- Add radix-2 complex and real FFT/IFFT with reusable twiddle plans, checked
  lengths, and numerical oracle coverage.
- Add symmetric and periodic windows, STFT/ISTFT weighted overlap-add,
  one-sided amplitude and power spectra, explicit dB conversion, and PSD.

### Fixed

- Reject incomplete trailing chunk headers inside the declared RIFF/WAVE extent.
- Return typed size/range errors for extreme operation dimensions instead of trapping.

### Developer tooling

- Check release-version consistency and document contribution and security-reporting workflows.
- Measure release-mode benchmarks with warmups, median/p95, throughput and 1/10/60-second workloads.

## 0.1.0 - 2026-12-31

First release, implemented in native Blood 0.0.28.

### Added

- Core data model: `AudioSpec`, `AudioBuffer` (interleaved f32, enforced
  invariants), `FrameRange`, `SampleFormat`, and the `AudioError` taxonomy
  with actionable context (`src/core/`).
- PCM decode/encode for little-endian U8, I16, I24, I32 and IEEE F32, F64
  with ties-away-from-zero rounding, saturating integer export (optional
  reject mode) and saturation reporting (`bloodaudio.pcm`).
- RIFF/WAVE reader and writer: PCM 8/16/24/32 and IEEE float 32/64,
  arbitrary chunk order, bounded checked parsing, malformed input corpus,
  256 MiB decoded-bytes limit, fact chunk for float writes, atomic writes
  (`bloodaudio.wav`).
- Signal generation: silence, sine, square, triangle, sawtooth with
  documented phase conventions and bounded phase accumulation
  (`bloodaudio.signal`).
- Buffer operations: slice, concat, pad, reverse (`bloodaudio.buffer`).
- Channel operations: extract, mean downmix to mono, mono-to-stereo, mono
  track assembly (`bloodaudio.channels`).
- Gain and levels: apply, apply_db, clip, peak_normalize
  (`bloodaudio.gain`); peak, peak_dbfs, rms, energy, zero-crossing rate
  (`bloodaudio.analysis`).
- Band-limited offline resampling (Hann-windowed sinc, anti-aliasing,
  measured response criteria) (`bloodaudio.resample`).
- Mixing: sum, fade_in, fade_out, fade_edges, crossfade (`bloodaudio.mix`).
- CLI `bloodaudio` with info/generate/convert/analyze/gain/concat, JSON
  output, overwrite protection and exit-code contract (`cli/`).
- Test suite: unit, integration, conformance (committed synthetic fixture
  corpus with manifest), robustness (malformed WAV corpus), CLI contract
  tests executing the built binary, downstream consumer package.
- Toolchain capability audit with executable probes (`probes/`,
  `docs/toolchain.md`, `docs/decisions/0001-toolchain.md`).
- Benchmarks with recorded measurements (`benchmarks/`).
- Nix flake (devShell, package, checks) and pinned GitHub Actions CI.
- Documentation: README, API reference, numerical contracts, architecture,
  roadmap, AGENTS.md.

### Notes

- License is MIT (owner decision 2026-12-31); the brief's proposed
  Apache-2.0 was reviewed and not adopted.
- Known limitations are listed in README "Limitations (v0.1)".
