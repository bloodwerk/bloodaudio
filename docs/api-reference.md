# API reference

All public symbols of bloodaudio 0.1.0. Blood has no import statements:
consumers reference symbols by their full dotted paths (a downstream package
declares `deps: [Dep { name: "bloodaudio" }]` and writes
`bloodaudio.signal.sine(...)`).

Conventions:

- Units are part of parameter names (`_seconds`, `_hz`, `_rate`, `frames`).
- Fallible functions declare `fails { bloodaudio.AudioError }`; propagate
  with `?`. File functions additionally declare
  `needs { std.sys.Fs }` (satisfied by `provide { std.sys.Host }`).
- Functional transformations take read borrows and return independent
  owned buffers; inputs are never modified. Constructors take ownership of
  their sample storage (`move samples`) or copy explicitly (`zeros`,
  clones).
- Complexity: all buffer operations are O(samples) with one output
  allocation; resampling is O(output_frames * taps * channels).

## Module `bloodaudio` (root, `src/core/`, `src/bloodaudio.blood`)

### Types

```text
AudioSpec   // @derive(Copy, Eq); positive sample_rate: u32, channels: u16
AudioBuffer // interleaved f32 storage with enforced invariants
FrameRange  // @derive(Copy, Eq); half-open [start, end)
SampleFormat = U8 | I16 | I24 | I32 | F32 | F64   // @derive(Copy, Eq, Show)
AudioError  // error taxonomy, see "Errors" below
```

### AudioSpec

```text
AudioSpec.new(sample_rate: u32, channels: u16) -> AudioSpec fails { AudioError }
AudioSpec.sample_rate(s) -> u32
AudioSpec.channels(s) -> u16
```

`new` fails `InvalidSampleRate` (rate 0) or `InvalidChannelCount` (0).

### FrameRange

```text
FrameRange.new(start: u64, end: u64) -> FrameRange fails { AudioError }
FrameRange.start(r) -> u64
FrameRange.end(r) -> u64
```

Fails `InvalidRange` when end < start. Empty ranges (start == end) are valid.

### AudioBuffer

```text
AudioBuffer.from_interleaved(spec: AudioSpec, move samples: Vec<f32>)
    -> AudioBuffer fails { AudioError }
AudioBuffer.zeros(spec: AudioSpec, frames: u64) -> AudioBuffer fails { AudioError }
AudioBuffer.spec(a) -> AudioSpec
AudioBuffer.frames(a) -> u64
AudioBuffer.sample_count(a) -> u64
AudioBuffer.duration_seconds(a) -> f64
AudioBuffer.samples(a) -> [f32]              // read-only view, borrows a
AudioBuffer.sample(a, frame: u64, channel: u64) -> f32 fails { AudioError }
```

Ownership: `from_interleaved` takes ownership of `samples` (no copy);
`zeros` allocates. Fields are private and validated at construction:
sample count must be divisible by channels (`InvalidShape`), all samples
must be finite (`NonFiniteSample`), sizes are checked against overflow
(`SizeOverflow`). `samples()` is a borrowing view; copy with
`audio.clone()` (built-in structural clone) when an owned value is needed.
Frames are derived from the sample count; no redundant state exists.

### Root convenience

```text
bloodaudio.version() -> str
bloodaudio.read(path: str) -> AudioBuffer needs { std.sys.Fs } fails { AudioError }
bloodaudio.write(path: str, buffer: AudioBuffer, options: bloodaudio.wav.WriteOptions)
    -> bloodaudio.wav.WriteReport needs { std.sys.Fs } fails { AudioError }
```

## Module `bloodaudio.pcm` (`src/pcm.blood`)

```text
ClipPolicy = Saturate | Reject          // @derive(Copy, Eq)
EncodeReport { data: Vec<u8>, saturated: u64 }

pcm.encode(samples: [f32], format: SampleFormat, clip: ClipPolicy)
    -> EncodeReport fails { AudioError }
pcm.decode(data: [u8], format: SampleFormat) -> Vec<f32> fails { AudioError }

pcm.encode_u8 / encode_i16 / encode_i24 / encode_i32 / encode_f32 / encode_f64
    (samples: [f32], clip: ClipPolicy) -> EncodeReport fails { AudioError }
pcm.decode_u8(data: [u8]) -> Vec<f32>
pcm.decode_i16 / decode_i24 / decode_i32 / decode_f32 / decode_f64
    (data: [u8]) -> Vec<f32> fails { AudioError }
```

Little-endian byte layouts; scaling, rounding (ties away from zero),
saturation and U8 bias follow docs/numerical-contracts.md. Decoding
validates byte alignment (`MalformedFile`) and rejects nonfinite float
payloads (`NonFiniteSample`). `decode_u8` is infallible. Complexity
O(samples); no per-sample allocation.

## Module `bloodaudio.signal` (`src/signal.blood`)

```text
signal.silence(duration_seconds: f64, spec: AudioSpec)
    -> AudioBuffer fails { AudioError }
signal.sine(frequency_hz: f64, duration_seconds: f64, sample_rate: u32,
            amplitude: f64 = 1.0, phase_rad: f64 = 0.0)
    -> AudioBuffer fails { AudioError }
signal.square(...)   // same signature
signal.triangle(...) // same signature
signal.sawtooth(...) // same signature
```

Mono output; `floor(duration_seconds * sample_rate)` frames. Validates
finite parameters, amplitude >= 0, 0 < frequency_hz < sample_rate/2,
duration >= 0 (`InvalidParameter`, `InvalidSampleRate`, `SizeOverflow`).
Phase conventions and the naive-waveform aliasing caveat are documented in
docs/numerical-contracts.md and in the module source. Complexity O(frames),
bounded phase accumulator (numerically stable for long signals).

## Module `bloodaudio.buffer` (`src/buffer.blood`)

```text
buffer.slice(audio: AudioBuffer, range: FrameRange) -> AudioBuffer fails { AudioError }
buffer.concat(buffers: Vec<AudioBuffer>) -> AudioBuffer fails { AudioError }
buffer.pad(audio, before_frames: u64, after_frames: u64) -> AudioBuffer fails { AudioError }
buffer.reverse(audio: AudioBuffer) -> AudioBuffer fails { AudioError }
```

- `slice`: half-open frame interval; `InvalidRange` when end > frames.
- `concat`: identical specs required (`IncompatibleSpec`); empty list fails
  `InvalidParameter`; one output allocation with checked totals
  (`SizeOverflow`).
- `pad`: zero-filled frames front and back.
- `reverse`: reverses frame order, channels stay grouped.

## Module `bloodaudio.channels` (`src/channels.blood`)

```text
channels.extract(audio, channel_index: u64) -> AudioBuffer fails { AudioError }
channels.to_mono(audio) -> AudioBuffer fails { AudioError }
channels.mono_to_stereo(audio) -> AudioBuffer fails { AudioError }
channels.from_mono_tracks(tracks: Vec<AudioBuffer>) -> AudioBuffer fails { AudioError }
```

- `extract`: mono output; `InvalidParameter` for out-of-range index.
- `to_mono`: arithmetic mean across channels in f64; not surround-aware,
  no normalization/clipping; mono input is an exact copy.
- `mono_to_stereo`: duplicates samples (L = R); nonmono input fails
  `IncompatibleSpec`.
- `from_mono_tracks`: track t becomes channel t (caller order preserved);
  all tracks must be mono with identical rate and length; empty list fails.

## Module `bloodaudio.gain` (`src/gain.blood`)

```text
gain.apply(audio, linear_factor: f64) -> AudioBuffer fails { AudioError }
gain.apply_db(audio, db: f64) -> AudioBuffer fails { AudioError }
gain.clip(audio, min: f64 = -1.0, max: f64 = 1.0) -> AudioBuffer fails { AudioError }
gain.peak_normalize(audio, target_dbfs: f64 = -1.0) -> AudioBuffer fails { AudioError }
```

Linear gain must be finite and nonnegative; `apply_db` uses 10^(dB/20) and
rejects nonfinite factors; both reject nonfinite or out-of-f32 results with
`NonFiniteSample` instead of clipping. `clip` requires finite ordered
bounds. `peak_normalize` requires target_dbfs <= 0 and returns silence
unchanged.

## Module `bloodaudio.analysis` (`src/analysis.blood`)

```text
analysis.peak(audio) -> f64
analysis.peak_dbfs(audio) -> f64
analysis.rms(audio) -> f64
analysis.energy(audio) -> f64
analysis.zero_crossing_rate(audio) -> f64 fails { AudioError }
```

Infallible metrics except `zero_crossing_rate` (mono-only,
`IncompatibleSpec` otherwise). Empty buffers give 0 (peak_dbfs of silence is
negative infinity). f64 accumulation over all samples.

## Module `bloodaudio.mix` (`src/mix.blood`)

```text
mix.sum(buffers: Vec<AudioBuffer>) -> AudioBuffer fails { AudioError }
mix.fade_in(audio, frames: u64) -> AudioBuffer fails { AudioError }
mix.fade_out(audio, frames: u64) -> AudioBuffer fails { AudioError }
mix.fade_edges(audio, in_frames: u64, out_frames: u64) -> AudioBuffer fails { AudioError }
mix.crossfade(left, right, overlap_frames: u64) -> AudioBuffer fails { AudioError }
```

Exact endpoint formulas are in docs/numerical-contracts.md. `sum` requires
identical specs AND frame counts, accumulates in f64 and rejects overflow
(`NonFiniteSample`). Fade lengths must fit the buffer (`InvalidRange`);
`fade_edges` rejects overlapping fades. `crossfade` requires identical
specs and overlap <= both lengths; output length is A+B-overlap.

## Module `bloodaudio.wav` (`src/io/wav.blood`)

```text
ReadOptions { max_decoded_bytes: u64 }   // @derive(Copy); .new() = 256 MiB
WriteOptions { format: SampleFormat, clip: pcm.ClipPolicy }  // @derive(Copy)
WriteReport { frames: u64, saturated: u64 }                  // @derive(Copy)

wav.decode(data: [u8], options: ReadOptions) -> AudioBuffer fails { AudioError }
wav.encode(buffer: AudioBuffer, options: WriteOptions) -> Vec<u8> fails { AudioError }
wav.read(path: str, options: ReadOptions) -> AudioBuffer needs { std.sys.Fs } fails { AudioError }
wav.write(path: str, buffer: AudioBuffer, options: WriteOptions)
    -> WriteReport needs { std.sys.Fs } fails { AudioError }
```

RIFF/WAVE PCM 8/16/24/32 and IEEE float 32/64 (little-endian). Errors:
`UnsupportedFormat` (RIFX, RF64, extensible, compressed tags, unsupported
bit depths), `MalformedFile` (structure, alignment, duplicates),
`TruncatedFile` (bounded extent violations), `ResourceLimit`
(max_decoded_bytes), `SizeOverflow` (RIFF 32-bit capacity), `IoError`
(file system), `NonFiniteSample` (float payloads). Full validation rules in
`docs/numerical-contracts.md`. Complexity O(bytes). Writes atomically replace an
existing path on success (sibling temporary file and rename); validation errors
occur before touching it. Atomic visibility is not a crash-durability guarantee
because no fsync contract is exposed.

## Errors

`AudioError` variants (payloads carry actionable context):

```text
InvalidSampleRate { rate }        InvalidChannelCount { channels }
InvalidShape { samples, channels } InvalidRange { start, end, frames }
InvalidParameter { name, detail }  NonFiniteSample { at }
IncompatibleSpec { detail }        UnsupportedFormat { format }
MalformedFile { detail, at }       TruncatedFile { at, need }
SizeOverflow { detail }            ResourceLimit { detail }
IoError { detail }                 UnsupportedOperation { detail }
```

`AudioError.message(e) -> str` renders a human-readable line with context
(used by the CLI on stderr). Invalid arguments are distinguished from
unsupported valid formats (`InvalidParameter` vs `UnsupportedFormat`).

## Example (runnable: `blood run bloodaudio.examples.main -- out.wav`)

```text
let tone = bloodaudio.signal.sine(440.0, 2.0, 24000, 0.5, 0.0)?
let speech = bloodaudio.signal.sine(220.0, 1.0, 48000, 0.25, 0.0)?
let stereo = bloodaudio.channels.mono_to_stereo(speech)?
let mono = bloodaudio.channels.to_mono(stereo)?
let converted = bloodaudio.resample.resample(mono, 24000, bloodaudio.resample.ResampleOptions.new())?
let output = bloodaudio.buffer.concat([tone, converted])?
bloodaudio.wav.write("output.wav", output, bloodaudio.wav.WriteOptions.new())?
```
