# v0.1.0 final agent handoff

Date: 2026-12-31. Task: implement the bloodaudio implementation brief in
full. This report separates verified results (commands actually run, with
evidence) from intentions (nothing is claimed unverified).

## Compiler and toolchain

- Blood `0.0.28 (#de7e0ab5, store vintage #b6a0044a)`, Linux x86_64
  (NixOS 26.05, WSL2, Intel Core Ultra 7 355). Toolchain pin in
  `workspace.blood`; full audit in `docs/toolchain.md`, decisions in
  `docs/decisions/0001-toolchain.md`.

## Verified results

### Build and test commands (all exit 0)

| Command | Result |
|---|---|
| `blood check` | `ok: check` |
| `blood test` | 76/76 passed (unit + conformance + robustness + integration) |
| `blood lint` | 0 findings |
| `bash tests/integration/cli_smoke.sh` | ALL CLI SMOKE TESTS PASSED (executes the actual binary) |
| `python3 reference/generate_fixtures.py --check` | fixtures ok (16 files + manifest hashes) |
| `blood run consumer.main` | consumer ok: 24000 frames at 48000 Hz (independent package) |
| `blood run bloodaudio.examples.main` | wrote 72000 frames; read back by Python `wave` |
| `nix build` / `nix run . -- --help` | working `bloodaudio` binary from the flake |
| `nix flake check` | all checks passed (package = check+test+build; cli-smoke; fixture check) |
| `/tmp/asig-venv/bin/python reference/compare_audiosig.py` | audiosig comparison: ok (pinned rev 5282c378) |

### Implemented modules (public API in docs/api-reference.md)

- `bloodaudio` root + `src/core/`: AudioSpec, AudioBuffer (interleaved f32,
  private fields, enforced invariants), FrameRange, SampleFormat,
  AudioError (14 variants with context payloads), `read`/`write`.
- `bloodaudio.pcm`: U8/I16/I24/I32/F32/F64 encode/decode, ClipPolicy,
  EncodeReport (saturation count).
- `bloodaudio.wav`: bounded RIFF/WAVE read/write for PCM 8/16/24/32 and
  IEEE float 32/64; ReadOptions (256 MiB default limit), WriteOptions,
  WriteReport; atomic writes.
- `bloodaudio.signal`: silence, sine, square, triangle, sawtooth.
- `bloodaudio.buffer`: slice, concat, pad, reverse.
- `bloodaudio.channels`: extract, to_mono, mono_to_stereo,
  from_mono_tracks.
- `bloodaudio.gain`: apply, apply_db, clip, peak_normalize.
- `bloodaudio.analysis`: peak, peak_dbfs, rms, energy,
  zero_crossing_rate.
- `bloodaudio.resample`: windowed-sinc offline resampler, ResampleOptions.
- `bloodaudio.mix`: sum, fade_in, fade_out, fade_edges, crossfade.
- CLI `bloodaudio`: info, generate sine, convert, analyze, gain, concat
  (std `cli` framework; JSON stdout, stderr errors, exit 0/1/2, overwrite
  and same-path protection).

### Measured results (not intentions)

- Resampler (48 -> 24 kHz, radius 32): constant interior gain error 0.0
  (threshold 0.1%), 1 kHz amplitude -0.00004 dB (threshold 0.2 dB),
  18 kHz alias at 6 kHz -97.9 dB (threshold -40 dB).
- Analytical sine RMS matches A/sqrt(2) within 1e-6.
- Benchmarks (release, 60 s stereo, `benchmarks/RESULTS.md`): PCM encode
  33 ms (175 MS/s), WAV write 45 ms, WAV read 11 ms, gain 8.3 ms
  (693 MS/s), mix 22.5 ms, resample 3.44 s; peak RSS 81816 KiB.
- Independent decoders: Python `wave` validated U8/I16/I24/I32 output;
  AudioSig (pinned) validated silence length, downmix means and peak.

## Files changed

Everything in this repository except `LICENSE` and the brief file:
`src/` (13 modules), `cli/main.blood`, `tests/` (fixtures + manifest,
integration smoke, conformance package, consumer package), `probes/`
(toolchain guards), `examples/`, `benchmarks/`, `reference/` (3 Python
dev tools), `docs/` (6 documents + 1 decision record), `AGENTS.md`,
`README.md`, `CHANGELOG.md`, `flake.nix`, `flake.lock`, `package.blood`,
`workspace.blood`, `package.lock`, `.github/workflows/ci.yml`, `.gitignore`,
`.gitattributes`, `plan.md` (taskledger).

## Deviations from the brief (all within its stated latitude)

1. Layout adapted to verified Blood conventions: unit tests are inline in
   module files; conformance tests live in a workspace package
   (`tests/conformance-pkg`); a permanent `probes/` package guards toolchain
   capabilities; `package.lock` (zero deps) added for the Nix builder.
2. `Result<T, AudioError>` pseudocode translated to idiomatic
   `fails { AudioError }` effect propagation; API names/units follow the
   brief.
3. Float WAV fixtures are hand-built byte structures (Python `wave`
   supports PCM only), as the brief anticipated.
4. CLI `generate` supports `sine` only (the brief's contract shows only
   sine); other waveforms are library API. Write commands additionally
   print a JSON report line (frames, saturated) on stdout.
5. CLI `concat` requires at least two inputs (usage error otherwise).
6. `convert --channels` supports 1 and 2; other counts fail
   `UnsupportedOperation` (no speaker-aware guessing, per the brief).

## Known defects and limitations (documented, not hidden)

- Allocation failure is a runtime trap, not a typed error (Blood runtime
  behavior); the WAV path is protected by `max_decoded_bytes` and checked
  sizes. Documented in docs/decisions/0001-toolchain.md.
- I32/F64 encode-decode round trips are not bit-exact through f32
  canonical storage (brief-mandated caveat).
- `fade_edges` rejects overlapping fade lengths (MVP rule).
- `zero_crossing_rate` is mono-only (contract).
- Square/triangle/sawtooth alias near Nyquist (documented, intended).
- Benchmarks are single-shot measurements on virtualized hardware.
- Local `nix` commands need the `path:.` prefix in this checkout (git
  sha256 object format vs Nix libgit2); CI and normal checkouts do not.
- Blood is pre-alpha: no compatibility guarantees before 1.0.

## Unsupported capabilities (intentionally absent, no placeholder APIs)

Compressed codecs, RF64/RIFX, WAVE_FORMAT_EXTENSIBLE, device enumeration,
playback/recording, real-time callbacks, streaming DSP, FFT/STFT,
LUFS/true peak, VAD, pitch tracking, time stretching, neural inference,
audio graphs, multichannel speaker mapping, SIMD kernels, Python bindings,
GUI. See docs/roadmap.md.

## Remaining tasks

None for v0.1 scope. Roadmap v0.2+ items are documented but not authorized.

## Minimal downstream example (compiles and runs)

`tests/consumer/` is an independent Blood package (`deps: [Dep { name:
"bloodaudio" }]`) performing generate -> write -> read -> resample ->
concat -> write; verified via `blood run consumer.main`. The brief's API
example is implemented and runnable as
`blood run bloodaudio.examples.main -- out.wav`.

## Release checklist (brief section 18), evaluated honestly

| Item | Status | Evidence |
|---|---|---|
| Native library importable by independent Blood program | pass | tests/consumer, examples (check-0051/0052) |
| Canonical buffer invariants enforced; no unchecked public mutation | pass | private fields, constructor-only writes, rejection tests |
| Supported WAV encodings independently validated; malformed rejected | pass | Python `wave` for PCM, hand-built float fixtures + conformance tests; 24 malformed cases rejected safely |
| All required DSP operations implemented and tested | pass | 76 tests across sections 8-12 |
| Resampling meets documented response criteria | pass | measured table above |
| CLI produces valid WAV and JSON with correct failure status | pass | CLI smoke suite, strict-JSON checks |
| Nix clean build and tests verified on stated target | pass | nix build, nix flake check (Linux x86_64) |
| No Python runtime dependency; fixture provenance recorded | pass | manifest.json, dev-only tooling |
| Benchmarks measured, limitations documented, license approved | pass | benchmarks + limitations done; license is MIT, confirmed by owner decision 2026-12-31 (the brief's proposed Apache-2.0 was not adopted) |
| No unsupported features advertised as implemented | pass | README limitations, roadmap, no placeholder APIs |

All implementation gates are met; the license-approval item was an owner
decision and is now resolved. Release publication has not been performed
and remains owner-initiated.

## Owner decisions (brief section 20 requests, answered 2026-12-31)

1. License: MIT is kept. The brief's proposed Apache-2.0 was reviewed and
   not adopted.
2. Breaking data-model decisions: approved as implemented (interleaved f32,
   WAV-first, strict functional transformations; resampler kernel and
   thresholds as proposed and measured).
3. External runtime dependencies: zero-dependency policy approved (the
   library stays std-only and FFI-free).
4. Release publication: the owner committed the tree; tagging/publishing


   remains owner-initiated and has not been performed.

## Engineering brief (2) task-0003 M1 handoff

Status: M1 hardening gates passed; awaiting milestone review before M2.
Date: 2026-12-31. Baseline HEAD: `8d2e659`. Toolchain: Blood 0.0.28
(`#de7e0ab5`), Linux x86_64, NixOS 26.05 under WSL2, Intel Core Ultra 7 355.

### Scope completed

- Revalidated baseline before edits. The initial suite passed 76/76; the final
  suite passes 81/81.
- `docs/toolchain.md` contains the executable Blood capability matrix used for the audit.
- Fixed incomplete trailing RIFF chunk headers inside the declared extent.
  Added 1-to-7-byte boundary cases, explicit policy for physical bytes beyond
  the RIFF extent, and 128 bounded seeded single-byte mutations.
- Added I24 half-LSB tie vectors and verified WAV validation failures preserve
  an existing destination while successful writes replace it. Documentation
  now distinguishes atomic visibility from crash durability. Filesystem failure
  injection is not available in this toolchain.
- Checked concat, padding, stereo expansion, fades, crossfade and sample-index
  arithmetic. Extreme dimensions now return typed errors instead of trapping.
  CLI smoke coverage now includes paths containing spaces.
- Added release-version consistency checks, synthetic fixture provenance gate,
  contributor guidance and security reporting instructions. MIT remains in
  force and no security contact was invented.
- Replaced single-shot benchmarking with two warmups and twenty measured runs,
  reporting median, nearest-rank p95, frame/sample throughput, audio time ratio
  and peak RSS for 1, 10 and 60 second 48 kHz workloads. See
  `benchmarks/RESULTS.md` for the actual environment and measurements.

### Validation

The integrated command sequence passed: `blood check`, `blood test` (81/81),
`blood lint` (0 findings), CLI build and smoke, version check and its two unit
tests, fixture consistency, downstream consumer, `nix build path:. --no-link`
and `nix flake check path:.`.

### Limitations and decisions

- The benchmark baseline covers 48 kHz mono/stereo and 1/10/60 seconds. It
  does not yet cover 44.1/96 kHz or six channels. Timing is virtualized and
  shared-host evidence, not a guarantee.
- Atomic write failure injection is unavailable; the test covers pre-write
  validation failure and successful replacement only.
- No license, dependency, roadmap, release tag or publication changes were made.

### Changed files

`src/io/wav.blood`, `src/pcm.blood`, `src/mix.blood`, `src/buffer.blood`,
`src/channels.blood`, `src/core/buffer.blood`, `tests/integration/cli_smoke.sh`,
`reference/check_versions.py`, `reference/test_check_versions.py`, `flake.nix`,
`README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`,
`docs/api-reference.md`, `docs/numerical-contracts.md`, `benchmarks/main.blood`
and `benchmarks/RESULTS.md`.

Next smallest task: propose and implement the radix-2 FFT/IFFT after M1 review.
The user-provided brief remains unmodified.

## Engineering brief (2) task-0003 M2 handoff

Status: BA-010 through BA-013 implemented and verified; paused for milestone review before M3. No stable ABI, release, tag or publication is implied.

Date: 2026-12-31. Toolchain: Blood 0.0.28 (`#de7e0ab5`), Linux x86_64, NixOS 26.05 under WSL2, Intel Core Ultra 7 355.

### Scope completed

- BA-010: added reusable radix-2 complex and real forward/inverse FFT plans, one-sided real spectra, checked size limits, numerical contract tests and a direct DFT oracle.
- BA-011: added rectangular, Hann, Hamming and Blackman windows in symmetric and periodic modes, with coherent gain, energy gain, energy sum and ENBW metrics.
- BA-012: added reusable STFT configuration, centered/uncentered and pad/drop policies, per-channel spectra, time/frequency mapping, and weighted overlap-add ISTFT with uncovered-sample rejection.
- BA-013: added magnitude, power, phase, one-sided scaling, coherent-gain-corrected tone amplitude, explicit-reference dB and energy-normalized one-sided PSD.
- Updated `docs/api-reference.md`, `docs/numerical-contracts.md`, README and changelog. Added repeatable FFT and STFT release benchmarks.

### Validation

| Command | Result |
|---|---|
| `blood test --show-output` | 99/99 passed (`check-0141`) |
| `blood check` | passed (`check-0142`) |
| `blood lint` | 0 findings (`check-0143`) |
| `git diff --check` | passed (`check-0144`) |
| CLI build and `bash tests/integration/cli_smoke.sh` | passed (`check-0130`, `check-0131`) |
| Fixture consistency | passed (`check-0132`) |
| Independent consumer | passed (`check-0133`) |
| `nix build path:. --no-link` | passed (`check-0145`) |
| `nix flake check path:.` | passed on rerun (`check-0146`) |
| `blood run --release bloodaudio.bench.main` | passed; FFT and STFT results recorded in `benchmarks/RESULTS.md` (`check-0127`) |

### Limitations

- STFT and ISTFT are full-buffer operations, capped at 16,777,216 complex bins and 16,777,216 interleaved output samples. Allocation exhaustion remains a runtime trap.
- PSD callers must supply the same window used for the analyzed spectrum. Coherent-gain amplitude correction is for bin-centered tones and is separate from PSD normalization.
- STFT performance was measured only for one-second 48 kHz stereo input at FFT sizes 1024 and 4096. Timings are shared WSL2 observations, not guarantees.
- No mel features, filters or convolution were added in M2. The supplied brief remains unmodified.

### Changed files

`src/fft.blood`, `src/window.blood`, `src/stft.blood`, `src/spectral.blood`, `src/bloodaudio.blood`, `docs/api-reference.md`, `docs/numerical-contracts.md`, `README.md`, `CHANGELOG.md`, `benchmarks/main.blood`, and `benchmarks/RESULTS.md`.
