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

## Module `bloodaudio.fft` (`src/fft.blood`)

```text
Complex32 { re: f32, im: f32 }       // @derive(Copy)
FftPlan.new(length: u64) -> FftPlan fails { AudioError }
FftPlan.length(plan: FftPlan) -> u64
FftPlan.forward(plan, input: [Complex32]) -> Vec<Complex32> fails { AudioError }
FftPlan.inverse(plan, input: [Complex32]) -> Vec<Complex32> fails { AudioError }
FftPlan.real_forward(plan, input: [f32]) -> Vec<Complex32> fails { AudioError }
FftPlan.real_inverse(plan, spectrum: [Complex32]) -> Vec<f32> fails { AudioError }
fft / ifft(input: [Complex32]) -> Vec<Complex32> fails { AudioError }
real_fft(input: [f32]) -> Vec<Complex32> fails { AudioError }
real_ifft(spectrum: [Complex32]) -> Vec<f32> fails { AudioError }
```

Only radix-2 lengths from 1 through 1,048,576 are accepted. Zero and non-power-of-two lengths fail `InvalidParameter`; lengths above the cap fail `ResourceLimit`.
Inputs are borrowed and unchanged, outputs are newly allocated. The API handles one signal at a time; it does not interpret channels or AudioBuffer layout.
Nonfinite inputs and results outside f32 range fail `NonFiniteSample`. No input is padded.

The complex forward transform is `X[k] = sum(x[n] * exp(-i*2*pi*k*n/N))`; it is unscaled. The inverse uses the positive sign and divides by N. A real transform returns N/2+1 bins. Bin 0 is DC; for even N, bin N/2 is Nyquist.
Those boundary bins must have zero imaginary part for `real_inverse`. For N=1, the sole bin is DC. Standalone functions create a plan per call; retain `FftPlan` to reuse its precomputed twiddles.
Each transform still allocates its output. Real transforms currently allocate more than one full-length complex work vector.

Example:

```text
let plan = bloodaudio.fft.FftPlan.new(8)?
let spectrum = plan.real_forward([0.0, 1.0, 0.0, -1.0, 0.0, 1.0, 0.0, -1.0])?
let restored = plan.real_inverse(spectrum.view_of())?
```

Plan construction stores N/2 twiddles in O(N) space; each execution is O(N log N). The explicit length cap bounds work allocations, but allocation failure remains a runtime trap in Blood.

## Module `bloodaudio.window` (`src/window.blood`)

```text
WindowKind = Rectangular | Hann | Hamming | Blackman
WindowMode = Symmetric | Periodic
Window.new(length: u64, kind: WindowKind, mode: WindowMode) -> Window fails { AudioError }
Window.length(w) -> u64
Window.coefficients(w) -> [f32]
Window.coherent_gain(w) -> f64
Window.energy_gain(w) -> f64
Window.energy_sum(w) -> f64
Window.enbw_bins(w) -> f64 fails { AudioError }
window.apply(audio: AudioBuffer, w: Window) -> AudioBuffer fails { AudioError }
```

Symmetric uses denominator N-1; periodic uses N. Length zero fails `InvalidParameter`; length one is `[1]` for all kinds. The current maximum is 1,048,576.

Gains are computed from the stored f32 coefficients: coherent gain is `sum(w)/N`, energy gain is `sum(w^2)/N`, and ENBW is `N*sum(w^2)/sum(w)^2`. ENBW fails when coherent gain is zero. `window.apply` requires one coefficient per frame, applies each coefficient independently to every channel, and does not normalize.

## Module `bloodaudio.stft` (`src/stft.blood`)

```text
StftCentering = Centered | Uncentered
StftEndPolicy = Pad | DropPartial
StftConfig.new(fft_size: u64, window_length: u64, hop_size: u64,
    kind: bloodaudio.window.WindowKind, mode: bloodaudio.window.WindowMode,
    centering: StftCentering, end_policy: StftEndPolicy)
    -> StftConfig fails { AudioError }
StftConfig.fft_size/window_length/hop_size(config) -> u64
StftConfig.centered/pad_end(config) -> bool
StftConfig.window_kind(config) -> bloodaudio.window.WindowKind
StftConfig.window_mode(config) -> bloodaudio.window.WindowMode
stft(audio: AudioBuffer, config: StftConfig) -> StftResult fails { AudioError }
istft(result: StftResult) -> AudioBuffer fails { AudioError }
StftResult.sample_rate/channels/original_frames/frame_count/fft_size/window_length/hop_size/bin_count -> integer metadata
StftResult.window_kind/window_mode(result) -> WindowKind/WindowMode
StftResult.bins(result) -> [bloodaudio.fft.Complex32]
StftResult.frame_bins(result, channel, frame) -> Vec<Complex32> fails { AudioError }
StftResult.frequency_hz(result, bin) -> f64 fails { AudioError }
StftResult.frame_time_seconds(result, frame) -> f64 fails { AudioError }

Require `0 < hop_size <= window_length <= fft_size`; `fft_size` follows the FFT power-of-two and size limits. Padding is zero extension only. Centered frames have a left pad of floor(window_length/2) and enough right pad to make window_length-1 total center padding. `Pad` adds zero-padded end frames to include a partial final window; `DropPartial` emits only full windows. Empty input produces zero frames.

Centered frame timestamps are `frame*hop/sample_rate`; uncentered timestamps are `(frame*hop + window_length/2)/sample_rate`. Frequency bin k is `k*sample_rate/fft_size`.

Spectrum storage is channel-major, then time frame, then frequency bin, at `(channel*frame_count + frame)*bin_count + bin`. Channels are transformed independently. `istft` reconstructs the recorded original length using weighted overlap-add and divides each sample by its accumulated `sum(w^2)` weight. It fails if any original sample has zero total weight, so unsupported boundary/hop combinations are not silently returned as silence.

STFT output is limited to 16,777,216 complex bins and ISTFT output to 16,777,216 interleaved samples. Allocations are full-buffer and are not recoverable on exhaustion.

## Module `bloodaudio.spectral` (`src/spectral.blood`)

```text
magnitude(spectrum: [Complex32]) -> Vec<f64> fails { AudioError }
power(spectrum: [Complex32]) -> Vec<f64> fails { AudioError }
phase(spectrum: [Complex32]) -> Vec<f64> fails { AudioError }
one_sided_amplitude(spectrum: [Complex32], fft_size: u64, window: Window)
    -> Vec<f64> fails { AudioError }
one_sided_magnitude(values: [f64], fft_size: u64) -> Vec<f64> fails { AudioError }
one_sided_power(values: [f64], fft_size: u64) -> Vec<f64> fails { AudioError }
amplitude_db(magnitudes: [f64], reference: f64, floor_db: f64) -> Vec<f64> fails { AudioError }
power_db(powers: [f64], reference: f64, floor_db: f64) -> Vec<f64> fails { AudioError }
power_spectral_density(spectrum: [Complex32], fft_size: u64,
    sample_rate: u32, window: Window) -> Vec<f64> fails { AudioError }
```

Magnitude and power are raw `|X|` and `|X|^2`; neither applies one-sided scaling or window compensation. `one_sided_magnitude` and `one_sided_power` double interior bins only, never DC or even-N Nyquist.

`one_sided_amplitude` additionally divides by the coefficient sum (window coherent gain times window length) and is intended for bin-centered tones; it does not divide by FFT size when the window is shorter than the FFT. dB functions use 20 log10(amplitude/reference) or 10 log10(power/reference), clamp silence and values below the explicit floor, and reject negative/nonfinite inputs or nonpositive/nonfinite references. Phase is in radians; phase of zero is zero.

PSD uses the one-sided periodogram `|X[k]|^2 / (sample_rate * sum(w^2))`, doubled only for interior bins. Units are input-units squared per Hz. Pass the same analysis window used for the FFT; PSD's energy normalization is distinct from coherent-gain compensation for tone amplitude. No PSD dB conversion or visualization is implicit.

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
