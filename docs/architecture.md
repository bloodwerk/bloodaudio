# Architecture

bloodaudio is a native Blood library plus a thin CLI. The CLI is a consumer
of the public library and carries no logic of its own beyond argument
parsing, JSON formatting and overwrite policy.

## Repository layout

```text
bloodaudio/
  README.md LICENSE CHANGELOG.md AGENTS.md
  flake.nix flake.lock package.blood workspace.blood package.lock
  src/
    bloodaudio.blood          // public root: version(), read(), write()
    core/{spec,buffer,format,error}.blood   // namespace bloodaudio
    pcm.blood                 // namespace bloodaudio.pcm
    buffer.blood              // namespace bloodaudio.buffer
    channels.blood            // namespace bloodaudio.channels
    signal.blood              // namespace bloodaudio.signal
    gain.blood                // namespace bloodaudio.gain
    analysis.blood            // namespace bloodaudio.analysis
    resample.blood            // namespace bloodaudio.resample
    mix.blood                 // namespace bloodaudio.mix
    io/wav.blood              // namespace bloodaudio.wav
  cli/main.blood              // package bloodaudio.cli (entry bloodaudio.cli.main)
  tests/
    fixtures/                 // committed synthetic corpus + manifest.json
    integration/cli_smoke.sh  // executes the actual CLI binary
    conformance-pkg/          // package conformance: fixture conformance tests
    consumer/                 // package consumer: independent downstream import
  probes/                     // package probes: toolchain capability guards
  examples/                   // package bloodaudio.examples
  benchmarks/                 // package bloodaudio.bench + RESULTS.md
  reference/                  // Python dev tooling (fixtures, AudioSig, WAV reader)
  docs/                       // this documentation set
```

## Module dependency direction

```text
core (spec, buffer, format, error)     no DSP or I/O dependencies
  <- pcm                               core only
  <- signal                            core, pcm (through constructors)
  <- buffer, channels                  core only
  <- gain                              core, analysis (peak for normalize)
  <- analysis                          core only
  <- mix                               core only
  <- resample                          core only
  <- wav                               core, pcm
  <- root (bloodaudio.blood)           wav convenience only
cli                                    public library only (no internals)
```

There are no circular dependencies; `core` is dependency-free. DSP modules
depend on core and only on the narrow primitives they need. Namespace
layout mirrors the module names (`bloodaudio.pcm`, `bloodaudio.wav`, ...);
Blood has no import statements, so consumers use full dotted paths and the
public root reexports the common entry points (`read`, `write`,
`version` plus the core types in namespace `bloodaudio`).

## Data model

- `AudioSpec`: validated (positive rate/channels), `Copy`, private fields.
- `AudioBuffer`: interleaved f32 frame-major storage in an owned `Vec<f32>`;
  private fields; invariants enforced at construction only (constructors
  are the single write path; there is no unchecked mutable storage
  exposure in v0.1). Frame count is derived from the sample count.
- `FrameRange`: half-open `[start, end)`, validated.
- `AudioError`: one typed taxonomy across all modules; payload fields
  carry field/chunk/offset context.
- In-place mutation APIs are deferred; every transformation returns an
  independent owned buffer (see docs/numerical-contracts.md).

## Extension boundaries (future seams, not implemented)

These are the boundaries future work would plug into. No placeholder public
APIs exist for them today.

| Future feature | Seam |
|---|---|
| Streaming readers/writers | `wav.decode`/`encode` operate on byte spans; a streaming layer would feed bounded chunks into the same bounded parser and PCM codecs. Real streaming needs stateful filters; independent chunk resampling is NOT equivalent. |
| FFT/STFT, filters, spectral features | new `bloodaudio.spectral` module depending on core only; analysis API is metric-shaped and stays stable. |
| LUFS, true peak | extend `bloodaudio.analysis` with new functions; existing metrics keep their contracts. |
| Codecs (FLAC etc.) | new `bloodaudio.<codec>` modules beside `wav`, sharing `pcm` and core; the ecosystem `flac` package exists and should be evaluated before implementing. |
| Device I/O, real-time | outside the library; the full-buffer memory model and non-real-time safety are documented, so a device layer would own its own buffering. |
| Planar buffers, f64 storage, tensor interop | new buffer kinds behind the same accessors; core contracts are versioned by this document. |
| Borrowed views (zero-copy slices) | `AudioBuffer.samples()` already hands out a read view; owned-view APIs would be additive. |

## Trust and capabilities

The package declares no FFI (`ffi: Ffi {}` is absent) and has zero
third-party runtime dependencies (blood's `std` only, plus platform host
services `std.sys.Fs`/`Stdio`). Downstream packages need no capability
flags to use the library. The Python tooling under `reference/` is
development-only and never enters the runtime closure.

## Where invariants are enforced

- Sample validity (finite, divisibility, sizes): `AudioBuffer`
  constructors, the only way to create buffers.
- PCM numeric policy: `bloodaudio.pcm` (single implementation, used by WAV
  and available directly).
- File structure: `bloodaudio.wav.decode` (bounded, checked arithmetic).
- Resource bounds: `max_decoded_bytes` in the WAV reader; tap/work bounds in
  the resampler.
- CLI policy (overwrite, same-path, exit codes): `cli/main.blood` only.
