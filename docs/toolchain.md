# Toolchain and phase-zero capability audit
Status: verified on Linux x86_64 (NixOS 26.05, WSL2) on 2026-12-31 (session date;
see git history for exact provenance). Every statement below was produced by an
executable probe; probe sources live in `probes/` and run with the normal test
suite or `blood run probes.main`.

## Compiler

| Item | Value |
|---|---|
| Compiler | Blood (`blood` CLI) |
| Version | `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)` |
| Invocation | `blood check`, `blood test`, `blood build`, `blood run`, `blood lint`, `blood map`, `blood pkg` |
| Supported target (verified) | Linux x86_64 (glibc, native code via Nix-provided Clang/LLD) |
| Installation method | Nix store binary (`/nix/store/z1hnvrwq4icniv7gmzs553ghcxqxq25q-blood-0.0.28`), also provided by this repo's `flake.nix` devShell via `bloodwerk.nix` |
| Toolchain pin | `toolchain: "0.0.28"` in `workspace.blood` |
| Test runner | `blood test` (inline `test "..." { }` blocks and sibling `*_tests.blood` files) |

Blood is pre-alpha: no backwards compatibility before 1.0. See
`docs/decisions/0001-toolchain.md` for the decisions this forces.

## Reproducible commands

```sh
blood check          # typecheck and ownership check (exit 0 ok, 2 not in a package)
blood test           # run tests (exit 0 all pass, 1 failures, 2 zero matches)
blood lint           # soundness, style and dead-code lints
blood build          # native binary build
nix flake lock path:.          # pin inputs (see git-format note below)
nix develop path:. -c blood check
nix develop path:. -c blood test
```

Git-format note: this checkout uses Git's `sha256` object format, which the
libgit2 fetcher inside Nix rejects (`unknown object format 'sha256'`). Invoke
flake commands with the `path:.` reference locally. Standard `sha1` checkouts
(for example a GitHub checkout in CI) work without the prefix. This is an
environment limitation, not a project defect.

## Package and module conventions (verified)

- One `package.blood` per package (`Package { name, version }`); `workspace.blood`
  groups members (`Workspace { members: [".", "probes"], toolchain: "0.0.28" }`).
- The root member at `"."` is the `bloodaudio` library. Internal subfolders keep
  the parent namespace; explicit `namespace a.b` declarations create dotted
  module paths inside one package (verified: `bloodprobe.pcm.encode_sample`).
- `pub` items are exported; `priv` items (and `priv` fields) are file-local.
- Tests are inline `test "name" { ... }` blocks or sibling `*_tests.blood` files;
  they run with `blood test`, are excluded from builds, and need no `fails` row.
- Downstream consumers depend on a member by name (`Dep { name: "bloodprobe" }`)
  and call exported symbols through their full dotted path; there are no import
  statements.
- Programs are `pub fn main()` functions; `blood run <entry>` runs them.

## Probe results

| Probe | Result | Evidence |
|---|---|---|
| Numeric types | f32/f64, u8-u64, i8-i64 available; integer `+ - *` and unary `-` trap on overflow in every build mode; `checked_*` fail, `wrapping_*` and `@overflow(wrap)` (function attribute) wrap; int-to-int `to_*()` conversions keep low bits (source-signedness widening); float-to-int `to_i32()`/`to_u32()` truncate toward zero and saturate (NaN -> 0); `f32.to_bits() -> u32`, `f64.to_bits() -> u64`, `f32.from_bits`, `f64.from_bits` exist | `probes/numeric_probe.blood` |
| Math | scalar math is built-in methods on `f32`/`f64`: `sin cos tan ln log10 exp pow sqrt floor ceil round trunc abs min max is_nan is_finite is_infinite`; `std.f64.PI` constants exist; `round()` rounds ties away from zero (`2.5 -> 3.0`, `-0.5 -> -1.0`); there is no `std` math module and no `.fabs()` (use `.abs()`) | `probes/math_probe.blood` |
| Storage | `Vec<T>` (24-byte owned buffer) with `with_capacity`, `push`, `[i]` (traps on OOB), `view_of()`/`items.slice_mut()` slice views; `std.bytes.Bytes` byte builders (`push_byte`, `push_u16_le`, `push_u32_le`, ...); allocation failure traps with `arena_out_of_memory` and is not recoverable | `probes/storage_probe.blood` |
| Ownership | value semantics with move/borrow; `mut` parameters are written in place (`f(mut x)` at the call); locals are mutable without `mut` (`let mut` is removed syntax); views (`view T`, `[T]`) borrow and cannot outlive lenders; `.clone()`/`.to_owned()`/`.to_vec()` copy; linear types (e.g. `std.test.TempDir`) must be consumed on every exit path and `defer` consumes them on error exits too | `probes/ownership_probe.blood` |
| Errors | `enum` errors with payloads, `fail .Variant`, `fails { E }` + `?` propagation, `try { .. } catch { E { .. } => .. }` recovery, `??` fallbacks; `std.sys.IoError` is a recoverable I/O error; uncaught failures exit 1 from programs | `probes/errors_probe.blood` |
| Files | whole-file binary read/write (`std.sys.Fs.read/write`); bounded in-memory parsing with `std.bytes.Reader` (LE/BE ints, `take`, `skip`, `seek`, `pos`, `remaining`; `Option` = EOF); `std.fs_ops.write_atomic(path, bytes)` for temp-file-plus-rename writes; `std.fs_ops.TempFile`, `std.r#test.TempDir`; `std.Vec.read_at` pread-style reads | `probes/files_probe.blood` |
| Modules | cross-file and cross-namespace calls inside one package via dotted paths; `priv` free functions callable by short name from sibling files; separate consumer package in a workspace imports the library by member name and builds/runs (`blood run consumer.main` exit 0) | `probes/` + `workspace.blood` member layout (consumer probe: see this file's history) |
| CLI | `pub fn main() -> u8` sets the exit code; `std.os.args()` excludes the program name (`args()[0]` is the first user argument); `std.sys.Stdio.write_out` writes stdout and can fail `std.sys.IoError`; `std.sys.Stdio.eprintln` writes stderr and cannot fail; uncaught failure exits 1. Verified: `blood run probes.main` (no args -> usage on stderr, exit 2; `fail` arg -> error on stderr, exit 1; otherwise one JSON line on stdout, exit 0) | `probes/cli_probe.blood` |
| Tests | `test "name" { assert ... }` blocks; a failing assert prints `1 != 2` and `blood test` exits 1; `blood test --list` lists and `-k TEXT` filters; discovered/executed/passed/failed counts printed; test files are excluded from builds | `blood test` runs (failure case exercised during audit and recorded here; permanent passing suite in `probes/*_probe.blood`) |
| Nix | `flake.nix` pins `nixpkgs` and `bloodwerk.nix` in `flake.lock`; devShell provides the identical compiler (`blood 0.0.28 (#de7e0ab5, ...)`); `nix develop path:. -c blood check` and `blood test` pass from a clean environment (13/13 tests) | `flake.nix`, `flake.lock`, checks `check-0003`/`check-0004` |

## Verified toolchain output for this repository

- `blood check` -> `ok: check`
- `blood test` -> `ok listed=0 picked=13 executed=13 passed=13 failed=0 skipped=0 refused=0`
- `nix develop path:. -c blood --version` -> `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)`

## Integration milestone M0 gate

The minimal sine-to-WAV vertical slice is the first integration milestone (M1,
`plan-todo-0002`). M0's gate (this document plus a reproducible build) is met by
the commands above.
