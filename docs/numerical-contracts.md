# Numerical contracts

Every rule below is enforced by code and covered by tests. Where a value was
measured rather than proven, the measurement is recorded with its tool and
environment. See `docs/decisions/0001-toolchain.md` for toolchain-driven
decisions and `benchmarks/RESULTS.md` for performance measurements.

## Canonical storage

- Interleaved f32, frame-major: `index = frame * channels + channel`.
- AudioBuffer invariants: positive sample rate, positive channel count,
  sample count divisible by channels, all samples finite. Values outside
  [-1, 1] are valid intermediate headroom; NaN and infinity are never valid
  buffer samples.
- Because canonical storage is f32 (24-bit mantissa), I32 and F64 encode ->
  decode round trips are NOT bit-exact. Conformance tests therefore compare
  against f32-resolved expected values (see
  `tests/conformance-pkg/conformance.blood`).

## Rounding and integer PCM

- Integer encode: `value * 2^(bits-1)` in f64, rounded ties AWAY from zero
  (verified: `0.5 -> 1`, `-0.5 -> -1`, `2.5 -> 3`), then saturated to the
  representable range. Positive full scale (1.0) maps to the maximum
  positive integer and counts as saturation; negative full scale (-1.0)
  maps exactly to the minimum. No dithering.
- U8: quantize to [-128, 127] with scale 2^7, then add 128. Decode:
  `(value - 128) / 128`.
- I16/I24/I32: decode `signed / 2^(bits-1)` with exact I24 sign extension.
- Clipping policy: integer export saturates by default (saturation count is
  reported in WriteReport/EncodeReport); `ClipPolicy.Reject` fails with
  `InvalidParameter` for samples outside [-1, 1]. Float export never clips
  and preserves finite headroom; `Reject` still guards the [-1, 1] range.
- Decoded floats must be finite; F64 payloads that overflow f32 are
  rejected with `NonFiniteSample`.

## Float metrics

- peak = max |sample| over all samples; RMS = sqrt(sum squares / count);
  energy = sum squares. All accumulate in f64.
- Empty buffers: peak = 0, RMS = 0, energy = 0.
- `peak_dbfs = 20 * log10(peak)`; for peak 0 the metric is negative
  infinity (a valid metric, not a valid audio sample). The CLI JSON renders
  it as `null` (verified strict-JSON parse).
- zero_crossing_rate: mono-only; sign transitions between adjacent samples
  with zero classified as nonnegative, divided by N-1; N < 2 gives 0.

## Gain and mixing

- Linear gain must be finite and >= 0; dB conversion is 10^(dB/20) with
  nonfinite factor/results rejected (including f32 overflow, which fails
  `NonFiniteSample` instead of clipping).
- peak_normalize leaves silence unchanged and requires target <= 0 dBFS.
- mix.sum accumulates in f64 and rejects sums outside the f32 range; there
  is no automatic normalization and no hidden limiter anywhere.
- Fades (L frames): fade-in factor i/(L-1), fade-out factor 1-i/(L-1) for
  L >= 2; L = 1 sets the endpoint to zero; L = 0 is a no-op copy. fade_edges
  rejects overlapping combined lengths in v0.1.
- Crossfade over O frames: complementary linear weights i/(O-1) for O >= 2,
  0.5/0.5 for O = 1, O = 0 concatenates; output length A+B-O.

## Buffer and channel operations

- Frame intervals are half-open [start, end); empty intervals are valid;
  out-of-bounds ranges fail `InvalidRange`.
- concat requires identical specs; from_mono_tracks requires mono tracks
  with identical rate and length and preserves caller order.
- to_mono is the arithmetic mean across channels (f64 accumulator), NOT a
  surround-aware downmix, with no normalization or clipping.
- reverse reverses frames, never individual interleaved samples.
- All transformations are purely functional: outputs are independent owned
  buffers and inputs are left unchanged (asserted in tests).

## Signal generation

- Frame counts use `floor(duration_seconds * sample_rate)` (AudioSig
  silence convention, verified equal against AudioSig).
- Phase conventions: sine `A*sin(theta)`; square `+A` for theta in
  [0, pi) else `-A`; triangle `(2/pi)*asin(sin(theta))*A` (peak +A at
  pi/2); sawtooth rises linearly from -A at theta = 0 across one cycle.
- Square, triangle and sawtooth are naive sampled waveforms: aliasing near
  Nyquist is expected and documented, not filtered.
- Generators use a bounded phase accumulator (wrapped to [0, 2*pi) every
  step); periodicity is asserted within 1e-6 after 8 periods.

## Radix-2 FFT

- Supported lengths are powers of two from 1 through 1,048,576. There is no
  implicit zero-padding and no arbitrary-length algorithm.
- Complex forward output uses the negative exponential and no normalization;
  inverse uses the positive exponential and divides each result by N. The
  forward and inverse operate on a borrowed input view and return independent
  output storage.
- Plans precompute N/2 forward twiddles and reuse them across calls. Bit
  reversal is performed without a separate permutation allocation. The output
  vector is allocated per call. Real transforms currently use a full complex
  work vector, then retain bins 0 through N/2.
- Real half-spectra contain N/2+1 bins. DC is bin 0; Nyquist is bin N/2 for
  even N. The DC and Nyquist imaginary components must be exactly zero for
  inverse real transforms. For N=1, the spectrum contains only DC.
- Roots are computed in f64 and stored as f32. Butterfly products and sums use
  f64 intermediates and are rounded to f32 at each stage. Nonfinite inputs or
  outputs outside the f32 range fail `NonFiniteSample` rather than silently
  propagating overflow.
- Independent O(N^2) DFT comparison at N=8 is asserted within 2e-5 absolute
  error. A deterministic bounded N=4096 complex round trip is asserted within
  1e-4 maximum absolute error. Tests also cover N=1, impulse, DC, exact-bin
  sine/cosine, Parseval, conjugate symmetry, invalid lengths and plan reuse.
- `FftPlan` is immutable during execution and has no global state. Its current
  cap and per-call allocations are implementation limits, not ABI guarantees.

## Windows, STFT and spectral quantities

- Supported windows: rectangular `1`, Hann `0.5 - 0.5*cos(phase)`, Hamming `0.54 - 0.46*cos(phase)`, Blackman `0.42 - 0.5*cos(phase) + 0.08*cos(2*phase)`. Symmetric uses `phase=2*pi*n/(N-1)`; periodic uses `phase=2*pi*n/N`. N=0 is invalid; N=1 is defined as `[1]`. Coefficients are computed in f64 and stored in f32. Coherent gain is `sum(w)/N`, energy gain is `sum(w^2)/N`, and ENBW is `N*sum(w^2)/sum(w)^2`; each is computed from stored coefficients.
- `window.apply` multiplies each frame of each channel by the same coefficient. It neither mixes channels nor normalizes samples.
- STFT requires `0 < hop <= window_length <= fft_size`. It applies the analysis window, zero pads from window length to FFT size, then computes each channel independently. The stored axes are channel, frame, bin, with one-sided bins `0..=fft_size/2`. Bin frequency is `k*sample_rate/fft_size`.
- Padding is zero extension. Centered mode adds `floor(window_length/2)` zeros on the left and `window_length-1-left` on the right, so frame 0 is centered at input sample 0. `Pad` emits enough frames to include a partial end; `DropPartial` emits full windows only. Empty input yields no frames. Uncentered time stamps use `frame*hop + window_length/2`; centered timestamps use `frame*hop`.
- ISTFT restores the stored original frame count. It reconstructs a real frame, multiplies by the synthesis window, accumulates samples and `w^2`, then divides by the accumulated weight. A zero-weight original sample is an error, not silent output. Reconstruction tolerance is 2e-4 for the tested centered periodic-Hann configuration with partial end padding; other configurations are checked at runtime for nonzero weights but are not exhaustively fixture-measured.
- Raw magnitude is `|X|`; raw power is `|X|^2`. One-sided magnitude and power double interior bins only, not DC or Nyquist. One-sided tone amplitude uses `alpha*|X|/sum(w)`, where alpha is 1 at DC/Nyquist and 2 at interior bins. This is coherent-gain compensation for bin-centered tones; it is distinct from PSD normalization.
- Amplitude dB is `max(floor_db, 20*log10(amplitude/reference))`; power dB is `max(floor_db, 10*log10(power/reference))`. Both reference and floor are explicit. Zero magnitude/power maps to the requested floor. Phase uses atan2 in radians, with zero spectrum phase defined as zero.
- One-sided periodogram PSD is `alpha*|X[k]|^2 / (sample_rate*sum(w^2))`, in input-units squared per Hz. Alpha is 1 at DC/Nyquist and 2 at interior bins. This energy normalization is not coherent-gain correction. No PSD decibel conversion or visualization is implicit.

## Resampling

Algorithm (brief section 11, implemented in `src/resample.blood`):

- `c = min(1, target/source)`, source coordinate `x = j * source/target`,
  kernel `w = c * sinc(c*(x-k)) * Hann(c*(x-k)/radius)` for
  `|c*(x-k)| <= radius`, radius default 32.
- Weights are normalized over the full support INCLUDING out-of-range taps
  (zero extension). Consequence: constant signals keep exact unit gain in
  the interior, while the first/last few output frames are attenuated
  toward zero (edge attenuation, expected and measured).
- Output length: nearest integer to `N * target / source` with ties upward,
  computed in checked integer arithmetic.
- f64 accumulation into validated f32; weights computed once per output
  frame and reused across channels; no resampling matrix is allocated.
- Pathological ratios fail `ResourceLimit` (kernel support > 2^20 taps or
  work > 2^40 tap-samples) instead of hanging.

Measured response (48 kHz -> 24 kHz, radius 32, `blood run
probes.measure.main`, Blood 0.0.28 release, Linux x86_64; numbers from
`docs/toolchain.md` evidence runs):

| Criterion | Threshold | Measured |
|---|---|---|
| Constant interior gain error | <= 0.1% | 0.0 (exact) |
| 1 kHz sine amplitude error | <= 0.2 dB | -0.00004 dB |
| 18 kHz sine alias at 6 kHz | <= -40 dB | -97.9 dB |

This is a reference algorithm proposed by the implementation brief, not a
claim of exact AudioSig parity. Deliberate differences from AudioSig
(length rule, kernel, storage) are recorded in
`reference/compare_audiosig.py`; aligned contracts (silence length,
downmix, peak) were verified equal against AudioSig commit 5282c378.

## WAV I/O

- Little-endian RIFF/WAVE only. PCM tag 1 (8/16/24/32 bit) and IEEE float
  tag 3 (32/64 bit) are supported; RIFX, RF64, extensible (0xFFFE) and
  compressed tags are rejected explicitly with `UnsupportedFormat`.
- Parsing is bounded and offset-checked with checked arithmetic; files
  larger than `max_decoded_bytes` (default 256 MiB) are refused before
  reading, and decoded sample storage is checked before allocation.
- Chunk order is arbitrary (fmt and data are located anywhere), unknown
  chunks are skipped, odd-size chunk padding is honored. Duplicate fmt or
  data chunks are rejected (documented MVP policy). Incomplete chunk headers
  inside the declared RIFF extent are malformed; bytes after it are ignored.
- fmt validation: minimum 16 bytes (extensions for tags 1/3 accepted and
  ignored), block_align must equal channels * bytes/sample, byte_rate must
  equal rate * block_align, data size must be divisible by block align.
- Float writes include a `fact` chunk with the frame count. Odd data
  payloads are padded to an even size with one zero byte counted in the
  RIFF size.
- Writes are atomic: all validation completes before the output is touched, then
  a sibling temporary file and rename replace an existing destination. A
  validation failure leaves the prior destination untouched. This describes
  atomic visibility, not crash durability; the standard library exposes no
  fsync contract.
- WriteReport reports frames written and the integer saturation count.

## Size and overflow behavior

- Concatenation, padding, stereo expansion and crossfade check frame and sample
  counts before allocation and return `SizeOverflow` on unrepresentable
  dimensions. `fade_edges` returns `InvalidParameter` for overlap or sum
  overflow. Out-of-range sample indices, including `u64::MAX`, return
  `InvalidRange` rather than trapping.

## Test tolerances

- Exact assertions for integer PCM bytes, shapes, frame counts and zeros.
- Ordinary f32 arithmetic: abs 1e-6 plus rel 1e-5 by default; analytic
  sine RMS is asserted at 1e-6 abs (measured error ~1e-8).
- Conformance fixtures: 1.5 LSB of the target encoding, or 2e-7 (one f32
  ulp) where f32 canonical storage dominates (I32, F32, F64).
- Resampling is judged by response and length criteria, never by unjustified
  sample-by-sample equality.
