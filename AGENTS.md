# AGENTS.md

Working agreement for humans and coding agents in this repository.

## Build and test commands

Run everything from the repository root (fixture tests use relative paths).

```sh
blood check                    # typecheck and ownership
blood test                     # native test suite (76+ tests)
blood lint                     # soundness/style lint (must be clean)
blood build bloodaudio.cli.main -o /tmp/bloodaudio   # build the CLI
bash tests/integration/cli_smoke.sh                  # CLI contract tests
python3 reference/generate_fixtures.py --check       # fixture consistency
blood run --release bloodaudio.bench.main            # benchmarks
nix build && nix flake check    # full gate (offline, sandboxed)
```

Do not claim completion for untested code. Do not report coverage
percentages without measured tooling.

## Invariants

- AudioBuffer construction is the only write path: positive sample rate and
  channel count, sample count divisible by channels, all samples finite.
  Never add a public way to mutate or bypass stored samples.
- Checked arithmetic for all sizes, offsets and counts (frames * channels,
  RIFF sizes, resampler lengths). Never rely on wrapping; never trap on
  malformed input.
- Integer PCM policy: value * 2^(bits-1), ties away from zero, saturating,
  positive full scale -> max positive integer, U8 +128 bias, no dithering.
  Float export preserves finite headroom; nothing is silently clipped and
  no DSP stage applies a hidden limiter or normalization.
- All transformations are purely functional: independent owned outputs,
  inputs unchanged.
- WAV parsing stays bounded: check `max_decoded_bytes` before allocating,
  validate every offset/size before reading it, reject duplicates and
  unsupported containers explicitly with typed errors.
- Writes are atomic (`std.sys.Fs.write_atomic`) after full validation.
- One error taxonomy (`AudioError`) with actionable context; invalid
  arguments (`InvalidParameter`) stay distinct from unsupported valid
  formats (`UnsupportedFormat`).
- Resampler: keep the documented kernel, length rule (ties upward) and
  full-support weight normalization; if the kernel changes, re-measure the
  response table in docs/numerical-contracts.md.
- No hidden format conversions: everything between canonical f32 and byte
  layouts goes through `bloodaudio.pcm`; canonical storage is interleaved
  f32 frame-major.
- No global mutable DSP state.

## Scope discipline

- No placeholder public APIs for deferred features (see docs/roadmap.md).
- No new runtime dependencies; the package stays FFI-free. Python under
  `reference/` is development tooling only and must never enter the runtime
  closure.
- Prefer a smaller verified release to a broad nonfunctional API.

## Fixture policy and provenance

- All fixtures are synthetic (ramps, silence, hand-built structures). No
  copyrighted recordings.
- Fixtures are generated ONLY by `python3 reference/generate_fixtures.py`;
  never hand-edit `tests/fixtures/`. Regeneration is an explicit command
  that must be committed together with `manifest.json` (parameters,
  tolerances, SHA-256 hashes). `--check` verifies consistency and runs in
  CI.
- AudioSig (pinned commit in `reference/compare_audiosig.py`) is a
  numerical oracle for aligned contracts only; record deliberate
  differences instead of claiming parity, and port no AudioSig code.
- Every fixed bug gets a minimal regression fixture or test.

## Documentation expectations

- Numerical behavior changes must update `docs/numerical-contracts.md`.
- Public API changes must update `docs/api-reference.md` and `CHANGELOG.md`
  (actual implemented changes only).
- Measured claims must carry their environment and tool (see
  `benchmarks/RESULTS.md`, `docs/toolchain.md`).
