#!/usr/bin/env python3
"""Check release version agreement without adding a runtime dependency."""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {
    "package.blood": r'(?m)^\s*version:\s*"([^"]+)"\s*$',
    "cli/package.blood": r'(?m)^\s*version:\s*"([^"]+)"\s*$',
    "src/bloodaudio.blood": r'pub fn version\(\) -> str\s*\{\s*"([^"]+)"',
    "cli/main.blood": r'@cli\.Command\(name:\s*"bloodaudio",\s*version:\s*"([^"]+)"\)',
    "flake.nix": r'(?m)^\s*version\s*=\s*"([^"]+)"\s*;',
    "README.md": r'v([0-9]+\.[0-9]+\.[0-9]+) is implemented and tested',
    "CHANGELOG.md": r'(?m)^## ([0-9]+\.[0-9]+\.[0-9]+) - ',
    "docs/api-reference.md": r'All public symbols of bloodaudio ([0-9]+\.[0-9]+\.[0-9]+)\.',
}


def version_values(root: Path = ROOT) -> dict[str, str]:
    values = {}
    for path, pattern in PATTERNS.items():
        match = re.search(pattern, (root / path).read_text(encoding="utf-8"))
        if match is None:
            raise ValueError(f"version marker not found in {path}")
        values[path] = match.group(1)
    return values


def mismatches(values: dict[str, str]) -> list[str]:
    expected = values["package.blood"]
    return [f"{path}: {actual} (expected {expected})" for path, actual in values.items() if actual != expected]


def main() -> int:
    try:
        values = version_values()
    except (OSError, ValueError) as error:
        print(f"version check failed: {error}", file=sys.stderr)
        return 1
    errors = mismatches(values)
    if errors:
        print("version mismatch:\n" + "\n".join(errors), file=sys.stderr)
        return 1
    print(f"version consistency ok: {values['package.blood']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
