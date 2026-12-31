# Benchmark records

Run: 2026-12-31. Results were collected with the repeatable harness in
`benchmarks/main.blood`; they are environment observations, not performance
guarantees.

## Environment and method

| Item | Value |
|---|---|
| Compiler | Blood 0.0.28 (`#de7e0ab5`, store vintage `#b6a0044a`) |
| Command | `blood run --release bloodaudio.bench.main` |
| Source revision | HEAD `8d2e659`; working tree contained uncommitted task changes |
| CPU | Intel(R) Core(TM) Ultra 7 355 |
| OS | Linux x86_64, NixOS 26.05, WSL2 kernel 6.18.33.2 |
| Inputs | Deterministic synthetic sine, 48 kHz, 1/10/60 seconds; stereo for PCM/WAV/gain/mix and mono for resampling |
| Iterations | 2 warmups, 20 measured runs per case |
| Statistics | Median and nearest-rank p95; p95 is the 19th sorted run for 20 samples |
| Peak RSS | 103,952 KiB (about 101.5 MiB), from `/proc/self/status` VmHWM |

Inputs are built before timing. Each result's shape is checked after its timer
stops. The harness reports frame and sample throughput, plus input audio seconds
processed per wall-clock second. WAV cases include file I/O and allocations;
PCM, gain, mix and resampling include their output allocations. No allocator
instrumentation is available. The WAV loop rewrites/reads a temporary file,
so cold and warm I/O are not separated.

## Results

Times are milliseconds. Throughput is millions per second. `audio x` is audio
seconds processed per wall-clock second.

### 1 second, 48 kHz

| Case | Frames | Ch | Median ms | p95 ms | Mframes/s | Msamples/s | Audio x |
|---|---:|---:|---:|---:|---:|---:|---:|
| PCM I16 encode | 48,000 | 2 | 0.479 | 0.507 | 100.248 | 200.497 | 2088.5 |
| PCM I16 decode | 48,000 | 2 | 0.042 | 0.044 | 1135.611 | 2271.222 | 23658.6 |
| WAV write PCM16 | 48,000 | 2 | 0.699 | 0.948 | 68.709 | 137.417 | 1431.4 |
| WAV read PCM16 | 48,000 | 2 | 0.085 | 0.157 | 562.957 | 1125.915 | 11728.3 |
| Gain | 48,000 | 2 | 0.103 | 0.115 | 466.282 | 932.564 | 9714.2 |
| Mix two | 48,000 | 2 | 0.147 | 0.168 | 327.069 | 654.138 | 6813.9 |
| Resample 48→24 kHz | 48,000 | 1 | 60.050 | 63.043 | 0.799 | 0.799 | 16.65 |

### 10 seconds, 48 kHz

| Case | Frames | Ch | Median ms | p95 ms | Mframes/s | Msamples/s | Audio x |
|---|---:|---:|---:|---:|---:|---:|---:|
| PCM I16 encode | 480,000 | 2 | 4.948 | 5.342 | 97.005 | 194.010 | 2020.9 |
| PCM I16 decode | 480,000 | 2 | 0.449 | 0.500 | 1068.481 | 2136.961 | 22260.0 |
| WAV write PCM16 | 480,000 | 2 | 7.534 | 8.643 | 63.714 | 127.429 | 1327.4 |
| WAV read PCM16 | 480,000 | 2 | 0.935 | 1.207 | 513.146 | 1026.291 | 10690.5 |
| Gain | 480,000 | 2 | 1.117 | 1.367 | 429.606 | 859.212 | 8950.1 |
| Mix two | 480,000 | 2 | 2.683 | 2.943 | 178.904 | 357.807 | 3727.2 |
| Resample 48→24 kHz | 480,000 | 1 | 724.397 | 1333.789 | 0.663 | 0.663 | 13.80 |

### 60 seconds, 48 kHz

| Case | Frames | Ch | Median ms | p95 ms | Mframes/s | Msamples/s | Audio x |
|---|---:|---:|---:|---:|---:|---:|---:|
| PCM I16 encode | 2,880,000 | 2 | 109.101 | 137.024 | 26.398 | 52.795 | 550.0 |
| PCM I16 decode | 2,880,000 | 2 | 11.051 | 19.553 | 260.616 | 521.232 | 5429.5 |
| WAV write PCM16 | 2,880,000 | 2 | 439.712 | 1398.823 | 6.550 | 13.099 | 136.5 |
| WAV read PCM16 | 2,880,000 | 2 | 23.188 | 37.052 | 124.202 | 248.404 | 2587.5 |
| Gain | 2,880,000 | 2 | 20.848 | 32.329 | 138.141 | 276.281 | 2877.9 |
| Mix two | 2,880,000 | 2 | 56.275 | 86.770 | 51.178 | 102.355 | 1066.2 |
| Resample 48→24 kHz | 2,880,000 | 1 | 5411.704 | 7856.701 | 0.532 | 0.532 | 11.09 |

## Interpretation and limitations

- The historical single-shot 60-second resampling observation was 3441 ms.
  `60 / 3.441` is about 17.4x real time, not 60x. The current repeated
  benchmark measured 5412 ms median (about 11.1x) and 7857 ms p95. These runs
  used a different harness and must not be treated as a controlled regression
  comparison.
- WAV write has a large p95 spread in the 60-second case. The WSL2 host and
  filesystem are shared and virtualized; investigate large repeatable changes
  on a controlled host before attributing them to the code.
- This baseline covers 48 kHz, mono/stereo, and 1/10/60-second inputs. It does
  not yet cover 44.1/96 kHz or six-channel inputs. The library remains a
  full-buffer implementation; the RSS result does not imply streaming bounds.
- Resampling remains the documented compute bottleneck. No absolute timing is a
  CI gate, and no real-time safety claim is made.
