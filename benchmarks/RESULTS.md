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
| Inputs | Deterministic synthetic sine, 48 kHz, 1/10/60 seconds; stereo for PCM/WAV/gain/mix and mono for resampling; one second stereo for STFT |
| Iterations | 2 warmups, 20 measured runs per case |
| Statistics | Median and nearest-rank p95; p95 is the 19th sorted run for 20 samples |
| Peak RSS | 103,824 KiB (about 101.4 MiB), from `/proc/self/status` VmHWM |

Inputs are built before timing. Each result's shape is checked after its timer
stops. The harness reports frame and sample throughput, plus input audio seconds
processed per wall-clock second. WAV cases include file I/O and allocations;
PCM, gain, mix and resampling include their output allocations. No allocator
instrumentation is available. The WAV loop rewrites/reads a temporary file,
so cold and warm I/O are not separated. FFT plan measurements include output
allocations; one-shot FFT measurements also include plan construction. STFT
measurements include full-buffer spectrum and per-frame allocations.

## Results

Times are milliseconds. Throughput is millions per second. `audio x` is audio
seconds processed per wall-clock second.

### 1 second, 48 kHz

| Case | Frames | Ch | Median ms | p95 ms | Mframes/s | Msamples/s | Audio x |
|---|---:|---:|---:|---:|---:|---:|---:|
| PCM I16 encode | 48,000 | 2 | 0.378 | 0.457 | 127.023 | 254.046 | 2646.3 |
| PCM I16 decode | 48,000 | 2 | 0.053 | 0.057 | 898.540 | 1797.080 | 18719.6 |
| WAV write PCM16 | 48,000 | 2 | 1.468 | 2.456 | 32.687 | 65.374 | 681.0 |
| WAV read PCM16 | 48,000 | 2 | 0.118 | 0.189 | 405.601 | 811.201 | 8450.0 |
| Gain | 48,000 | 2 | 0.138 | 0.277 | 346.763 | 693.526 | 7224.2 |
| Mix two | 48,000 | 2 | 0.185 | 0.245 | 259.301 | 518.602 | 5402.1 |
| Resample 48→24 kHz | 48,000 | 1 | 113.042 | 124.694 | 0.425 | 0.425 | 8.85 |

### 10 seconds, 48 kHz

| Case | Frames | Ch | Median ms | p95 ms | Mframes/s | Msamples/s | Audio x |
|---|---:|---:|---:|---:|---:|---:|---:|
| PCM I16 encode | 480,000 | 2 | 4.603 | 6.034 | 104.291 | 208.581 | 2172.7 |
| PCM I16 decode | 480,000 | 2 | 0.879 | 1.380 | 546.244 | 1092.488 | 11380.1 |
| WAV write PCM16 | 480,000 | 2 | 12.599 | 13.939 | 38.097 | 76.195 | 793.7 |
| WAV read PCM16 | 480,000 | 2 | 1.549 | 1.987 | 309.946 | 619.893 | 6457.2 |
| Gain | 480,000 | 2 | 1.912 | 3.024 | 251.029 | 502.059 | 5229.8 |
| Mix two | 480,000 | 2 | 2.450 | 3.201 | 195.942 | 391.885 | 4082.1 |
| Resample 48→24 kHz | 480,000 | 1 | 1453.908 | 1977.746 | 0.330 | 0.330 | 6.88 |

### 60 seconds, 48 kHz

| Case | Frames | Ch | Median ms | p95 ms | Mframes/s | Msamples/s | Audio x |
|---|---:|---:|---:|---:|---:|---:|---:|
| PCM I16 encode | 2,880,000 | 2 | 31.148 | 36.165 | 92.461 | 184.922 | 1926.3 |
| PCM I16 decode | 2,880,000 | 2 | 5.295 | 5.991 | 543.956 | 1087.911 | 11332.4 |
| WAV write PCM16 | 2,880,000 | 2 | 156.463 | 449.876 | 18.407 | 36.814 | 383.5 |
| WAV read PCM16 | 2,880,000 | 2 | 12.534 | 14.949 | 229.777 | 459.554 | 4787.0 |
| Gain | 2,880,000 | 2 | 13.603 | 18.803 | 211.711 | 423.421 | 4410.6 |
| Mix two | 2,880,000 | 2 | 33.580 | 43.470 | 85.765 | 171.530 | 1786.8 |
| Resample 48→24 kHz | 2,880,000 | 1 | 6263.573 | 10005.660 | 0.460 | 0.460 | 9.58 |

## FFT measurements

The reusable case constructs one `FftPlan` outside timing and runs forward
transforms repeatedly. The one-shot case includes plan construction and twiddle
precomputation. Inputs are deterministic complex sine/cosine values. Each case
used two warmups and twenty measured runs. Throughput is millions of complex
samples per second.

| N | Case | Median ms | p95 ms | Mcomplex/s |
|---:|---|---:|---:|---:|
| 256 | Reused plan forward | 0.006406 | 0.006672 | 39.963 |
| 256 | One-shot forward | 0.008628 | 0.009428 | 29.671 |
| 1,024 | Reused plan forward | 0.031699 | 0.032046 | 32.304 |
| 1,024 | One-shot forward | 0.040447 | 0.047611 | 25.317 |
| 4,096 | Reused plan forward | 0.144948 | 0.169681 | 28.258 |
| 4,096 | One-shot forward | 0.161731 | 0.194095 | 25.326 |
| 16,384 | Reused plan forward | 0.638337 | 1.009307 | 25.667 |
| 16,384 | One-shot forward | 0.754424 | 0.921412 | 21.717 |

## STFT measurements

Each case analyzes one second of deterministic 48 kHz stereo input with a
centered periodic Hann window and `Pad` end policy. The plan and window are
reused. Throughput counts both channel-frame transforms and their one-sided
complex bins. Results include full-buffer allocations.

| FFT size | Hop | Input frames | Output frames | Channels | Median ms | p95 ms | Mframes/s | Mcomplex/s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,024 | 256 | 48,000 | 189 | 2 | 13.398 | 14.555 | 0.0282 | 14.474 |
| 4,096 | 1,024 | 48,000 | 48 | 2 | 15.269 | 17.891 | 0.0063 | 12.882 |

## Interpretation and limitations

- The historical single-shot 60-second resampling observation was 3441 ms.
  `60 / 3.441` is about 17.4x real time, not 60x. This repeated run measured
  6264 ms median (about 9.6x) and 10006 ms p95. The harness and host load differ,
  so this is not a controlled regression comparison.
- The 60-second WAV write p95 is about 2.9 times its median. The WSL2 host and
  filesystem are shared and virtualized; investigate repeatable changes on a
  controlled host before attributing them to the code.
- The PCM/WAV baseline covers 48 kHz, mono/stereo and 1/10/60-second inputs.
  STFT covers one second, 48 kHz stereo, FFT sizes 1024 and 4096. It does not
  cover 44.1/96 kHz or six-channel inputs. The library remains a full-buffer
  implementation; the RSS result does not imply streaming bounds.
- Resampling remains the documented compute bottleneck. No absolute timing is a
  CI gate, and no real-time safety claim is made.
