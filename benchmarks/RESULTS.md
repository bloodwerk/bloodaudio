# Benchmark records

Run: 2026-12-31 (session date; see git history for provenance)

## Environment

| Item | Value |
|---|---|
| Compiler | Blood 0.0.28 (#de7e0ab5) |
| Build/run flags | `blood run --release bloodaudio.bench.main` (optimized; `run` defaults to `--dev` / -O0) |
| CPU | Intel(R) Core(TM) Ultra 7 355 (WSL2 virtualized) |
| OS | Linux x86_64, NixOS 26.05 |
| Sample rate | 48000 Hz |
| Input | synthetic sine buffers (see benchmarks/main.blood) |
| Peak RSS | 81816 KiB (process high-water mark via /proc/self/status VmHWM) |

Single-shot wall-clock measurements (`std.perf.now_ns`); no warmup, no
statistical repetition. Treat as order-of-magnitude, not as performance
claims. Virtualized CPU and shared memory bandwidth apply.

## Results

### 1 s buffers

| Case | Frames | Ch | Wall (ms) | Throughput (MSamples/s) |
|---|---|---|---|---|
| pcm_encode_i16 | 48000 | 2 | 0.57 | 169.7 |
| pcm_decode_i16 | 48000 | 2 | 0.18 | 544.7 |
| wav_write_pcm16 | 48000 | 2 | 0.79 | 121.3 |
| wav_read_pcm16 | 48000 | 2 | 0.09 | 1088.7 |
| gain_apply | 48000 | 2 | 0.10 | 961.2 |
| mix_sum_2 | 48000 | 2 | 0.34 | 283.9 |
| resample_48k_to_24k | 48000 | 1 | 54.0 | 0.89 |

### 60 s buffers

| Case | Frames | Ch | Wall (ms) | Throughput (MSamples/s) |
|---|---|---|---|---|
| pcm_encode_i16 | 2880000 | 2 | 33.0 | 174.5 |
| pcm_decode_i16 | 2880000 | 2 | 12.6 | 455.5 |
| wav_write_pcm16 | 2880000 | 2 | 45.4 | 127.0 |
| wav_read_pcm16 | 2880000 | 2 | 11.0 | 521.4 |
| gain_apply | 2880000 | 2 | 8.3 | 692.9 |
| mix_sum_2 | 2880000 | 2 | 22.5 | 255.5 |
| resample_48k_to_24k | 2880000 | 1 | 3441.0 | 0.84 |

## Notes

- Buffer operations (PCM, gain, mix, WAV) are O(N) with one output
  allocation and no per-sample heap allocation; throughput is stable from
  1 s to 60 s as expected.
- Resampling is O(output_frames * taps * channels) by design (windowed
  sinc, ~129 taps at 48->24 kHz with radius 32) and computes sin/cos per
  tap; it is the documented performance bottleneck of v0.1. No claim of
  real-time safety: 60 s of audio takes ~3.4 s to resample here, which
  leaves headroom at 60x real time but is not a streaming implementation.
- Memory model is full-buffer: peak RSS (~80 MiB) reflects the 60 s
  stereo input (23 MiB) plus independent output buffers and encode
  intermediates living simultaneously inside one benchmark loop iteration.
