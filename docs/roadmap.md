# Roadmap

Not implementation authorization. v0.1.0 is the current implemented and
tested release; the items below describe intended future direction and the
seams they build on (see docs/architecture.md).

## v0.2

FFT/STFT, window functions, filters (IIR/FIR), spectral features,
LUFS (BS.1770) and true peak. These extend `bloodaudio.analysis` and add a
`bloodaudio.spectral` module without changing core contracts.

## v0.3

Speech algorithms from the AudioSig family (VAD, pitch tracking, WSOLA
time stretching, intelligibility metrics). Contracts will be compared
against the pinned AudioSig revision as with v0.1 resampling; deliberate
differences will be recorded, not silently reconciled.

## v0.4

Streaming readers/writers and optional codecs (FLAC first, likely via the
ecosystem `flac` package once evaluated). Streaming must use bounded chunks
and stateful filters; the v0.1 resampler is offline-only and must not be
pretended equivalent to a streaming implementation.

## v0.5

Device backends, ring buffers, real-time processing. Requires an ownership
and buffering model that v0.1 deliberately does not have.

## v1.0

Stable core interoperability and measured performance contracts. Before
1.0, Blood itself makes no compatibility promises, so bloodaudio tracks the
compiler and records breakage in CHANGELOG.md.

## Standing constraints

- Codec and device dependencies stay optional; separate packages only when
  build or dependency boundaries justify them.
- Future borrowed views, planar buffers, f64 storage and tensor interop must
  preserve or explicitly version the core contracts in
  docs/numerical-contracts.md.
- No placeholder public API is added before the feature works and is
  tested.
