# Contributing

## Before proposing a change

- Keep runtime code in native Blood and avoid adding third-party runtime dependencies.
- Preserve the constructor-only `AudioBuffer` invariant and the numerical contracts in `docs/numerical-contracts.md`.
- Do not add placeholder public APIs. Describe deferred work in `docs/roadmap.md`.
- For a behavior fix, add a minimal regression test. Keep fixture changes synthetic and regenerate them only with `python3 reference/generate_fixtures.py`, committing the manifest with the fixtures.

## Verification

Run from the repository root:

```sh
blood check
blood test
blood lint
bash tests/integration/cli_smoke.sh
python3 reference/check_versions.py
python3 reference/generate_fixtures.py --check
nix build path:.
nix flake check path:.
```

Report the exact commands and results. Do not describe checks as passing unless they were executed. Update API and numerical documentation when public behavior changes. Do not publish, tag, change licensing or promise ABI stability without maintainer approval.
