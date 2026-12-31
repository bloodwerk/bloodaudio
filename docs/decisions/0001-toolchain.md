# 0001 - Toolchain capability decisions

Status: accepted (phase-zero audit, 2026-12-31)
Evidence: `docs/toolchain.md`, `probes/` (executable, part of `blood test`)

## Context

The implementation brief specifies behavior in language-neutral pseudocode and
requires an actual capability audit of the Blood compiler before implementation.
Blood 0.0.28 is pre-alpha with no backwards compatibility before 1.0. All
findings below come from executable probes, not documentation assumptions.

## Findings and decisions

### Math and numerics

- Scalar math (`sin cos tan ln log10 exp pow sqrt floor ceil round trunc abs min
  max`) and float classification (`is_nan is_finite is_infinite`) are built-in
  methods on `f32`/`f64`. There is no `std` math module and no `.fabs()`; use
  `.abs()`. Decision: call the built-in methods directly. All functions the
  brief requires are available, so no approximation is shipped.
- `round()` rounds ties away from zero (`2.5 -> 3.0`, `-0.5 -> -1.0`). This is
  exactly the rounding the brief requires for integer PCM encoding. Decision:
  PCM encode scaling uses `x.round()` after f64 scaling.
- Integer `+ - *` and unary `-` trap on overflow in every build mode; `checked_*`
  operations fail with `std.Overflow`, `wrapping_*` and `@overflow(wrap)` (a
  function attribute) wrap. Decision: buffer size arithmetic (frames * channels,
  byte offsets, RIFF sizes) uses checked operations and returns typed
  `SizeOverflow`/`InvalidShape` errors instead of relying on traps, so malformed
  input never panics. Wrapping arithmetic is never used for sizes.
- Float-to-int conversions (`to_i32()`, `to_u32()`, ...) truncate toward zero and
  saturate, mapping NaN to 0. Decision: PCM encode validates finiteness first
  (rejecting NaN/inf with `NonFiniteSample`), then scales and uses `.round()`
  with explicit saturation bounds, so the saturating cast is only a final guard.
- `f32/f64` bit access exists (`to_bits`, `from_bits`). Decision: IEEE float WAV
  encode/decode uses these; no unsafe or byte-casting tricks.

### Storage and allocation

- `Vec<f32>` is the owned contiguous buffer type (24-byte inline/heap buffer).
  Indexing `v[i]` traps on out-of-bounds; `v.get(i)` fails `NotFound`; slice
  views (`view_of()[a..b]`, `items.slice_mut`) borrow. Decision: `AudioBuffer`
  stores `Vec<f32>` with `priv` fields; public accessors expose read-only views
  or documented copies, no unchecked mutable storage exposure.
- Allocation failure traps (`arena_out_of_memory`); it is not a recoverable
  error. Decision: document this limit honestly (the brief allows this). All
  allocations are preceded by checked size arithmetic and the WAV reader enforces
  the configurable decoded-bytes limit (default 256 MiB) before allocation, so
  untrusted input cannot force an allocation failure.

### Ownership and errors

- Value semantics with move/borrow; `mut` parameters are mutated in place and
  written `f(mut x)` at call sites; `let mut` is removed syntax. Linear types
  (e.g. `std.test.TempDir`) must be consumed on every exit path and `defer`
  consumes them on error paths. Decision: functional transformations take read
  borrows and return fresh owned buffers (matching the brief); in-place APIs are
  deferred; file handles and temp files use `defer` cleanup.
- Typed errors map directly to the brief's taxonomy: a `pub enum AudioError`
  with the brief's variants (payloads carry field/chunk/offset context),
  propagated with `fails { AudioError }` and `?`, recovered with
  `try { .. } catch { .. }`. This is Blood's idiomatic equivalent of
  `Result<T, AudioError>`; the two are isomorphic (`std.Result` also exists for
  cases where an owned value is more convenient). `std.sys.IoError` from file
  operations is wrapped into `AudioError.IoError` at the API boundary.

### Files and WAV I/O

- Whole-file binary read/write (`std.sys.Fs.read/write`) plus
  `std.bytes.Reader` (LE/BE integers, `take`/`skip`/`seek`, `Option` = EOF) give
  bounded in-memory parsing. Decision: WAV decoding parses a bounded
  in-memory byte buffer with checked offset arithmetic (no underlying seek
  needed, so the brief's "bounded sequential parsing" fallback is not
  required).
- `std.sys.Fs.read_regular_bounded(path, max_bytes)` refuses to read a file
  above a bound without loading it, and `std.sys.Fs.lstat` gives the size up
  front. Decision: `wav.read` stats and bounds the file read at
  `max_decoded_bytes` (default 256 MiB) before allocating, matching the
  brief's "check before allocation" requirement; `wav.decode` re-checks the
  decoded sample bytes.
- `std.sys.Fs.write_atomic` implements the brief's preferred temporary
  sibling plus rename policy with only the `std.sys.Fs` host capability (no
  FFI): failures before the rename leave the previous file intact. Decision:
  `wav.write` validates fully, then uses `std.fs_ops`-style atomic replace
  through `std.sys.Fs.write_atomic`. (The `std.fs_ops.write_atomic` variant
  needs `std.os.Libc` and an `ffi: Ffi {}` capability and is not used.)
### Modules, programs and tests

- No import statements; symbols use full dotted paths. Dotted `namespace a.b`
  declarations give module-like paths inside one package; `priv` is file-local.
  Decision: the library uses one package with `bloodaudio` (root: core types and
  read/write/resample helpers) and `bloodaudio.<module>` namespaces
  (`pcm`, `buffer`, `channels`, `signal`, `gain`, `analysis`, `resample`, `mix`,
  `wav`), matching the brief's call shapes (`audio.signal.sine`, ...) as closely
  as the language allows. The brief's `src/` tree is kept as the folder layout.
- `pub fn main() -> u8` is a program; the return value is the process exit code
  and the entry name is `<namespace>.main`. Uncaught failures exit 1. This maps
  1:1 to the CLI contract (0 success, 1 processing failure, 2 usage).
- Tests are inline `test "name" { assert ... }` blocks, excluded from builds,
  discovered with `--list`/`-k`, and `blood test` exits 1 on failure. Decision:
  unit tests live next to the code they cover; the phase-zero probes stay in the
  `probes` workspace member permanently so toolchain assumptions remain guarded.

### Nix

- `bloodwerk.nix` packages the exact compiler (`packages.<system>.blood`, overlay
  `bloodwerk.overlays.default`, `pkgs.buildBloodPackage` for offline package
  builds). Decision: `flake.nix` pins `bloodwerk.nix` and `nixpkgs` in
  `flake.lock`; the devShell provides the compiler and development-only Python;
  no Python in the runtime closure.
- This checkout uses Git's `sha256` object format, which Nix's libgit2 fetcher
  rejects. Decision: document `path:.` invocation for local flake commands;
  CI and standard `sha1` checkouts need no workaround. Converting the
  repository's Git format is an owner decision and is not done here.

## Consequences

- The brief's pseudocode signatures translate to `fails { AudioError }` methods
  on `bloodaudio.*` namespaces; this is recorded in the API reference.
- Every module can be implemented natively in Blood with the primitives above;
  no capability blocker exists for the v0.1 scope. The only honest limitations
  are the unrecoverable allocation failure (mitigated by bounded decoding) and
  the untested non-Linux-x86_64 targets.
