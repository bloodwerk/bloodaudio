#!/usr/bin/env bash
# CLI contract tests (brief section 13): this script builds the actual
# bloodaudio binary and executes it against the full command matrix,
# asserting exit codes, JSON output, stderr error text and overwrite
# protection. Python 3 is development-only tooling used to validate JSON
# with the standard library; it is never part of the runtime closure.
#
# Usage: bash tests/integration/cli_smoke.sh   (from the repository root)

set -u

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
BIN="$WORK/bloodaudio"

failures=0

check() {
    local name="$1" expected_code="$2" actual_code="$3"
    if [ "$expected_code" = "$actual_code" ]; then
        echo "ok   $name (exit $actual_code)"
    else
        echo "FAIL $name: expected exit $expected_code, got $actual_code"
        failures=$((failures + 1))
    fi
}

check_json() {
    local name="$1" file="$2"
    if python3 -c "import json,sys; json.load(open(sys.argv[1]))" "$file" 2>/dev/null; then
        echo "ok   $name (valid JSON)"
    else
        echo "FAIL $name: output is not valid JSON: $(cat "$file")"
        failures=$((failures + 1))
    fi
}

check_contains() {
    local name="$1" needle="$2" file="$3"
    if grep -qF "$needle" "$file"; then
        echo "ok   $name (contains '$needle')"
    else
        echo "FAIL $name: '$needle' not found in: $(cat "$file")"
        failures=$((failures + 1))
    fi
}

check_empty() {
    local name="$1" file="$2"
    if [ ! -s "$file" ]; then
        echo "ok   $name (empty)"
    else
        echo "FAIL $name: expected empty output, got: $(cat "$file")"
        failures=$((failures + 1))
    fi
}

echo "== build =="
( cd "$ROOT" && blood build bloodaudio.cli.main -o "$BIN" ) || {
    echo "FAIL build failed"
    exit 1
}

cd "$WORK"

echo "== help and version =="
"$BIN" --help >out 2>err; check "--help" 0 $?
check_contains "--help lists commands" "Commands:" out
check_empty "--help keeps stdout-only policy" err
"$BIN" --version >out 2>err; check "--version" 0 $?
check_contains "--version prints version" "0.1.0" out

echo "== generate =="
"$BIN" generate sine --frequency 440 --duration 2 --sample-rate 24000 --amplitude 0.5 --output tone.wav >out 2>err
check "generate sine" 0 $?
check_json "generate report" out
check_empty "generate stderr" err
python3 - <<'EOF'
import json
report = json.load(open("out"))
assert report == {"frames": 48000, "saturated": 0}, report
EOF
[ $? -eq 0 ] && echo "ok   generate report values" || { echo "FAIL generate report values"; failures=$((failures + 1)); }

"$BIN" generate square --frequency 440 --duration 1 --sample-rate 8000 --output q.wav >out 2>err
check "generate unsupported waveform" 2 $?
check_contains "unsupported waveform message" "unsupported waveform" err
check_empty "unsupported waveform keeps stdout clean" out

"$BIN" generate sine --frequency 0 --duration 1 --sample-rate 8000 --output bad.wav >out 2>err
check "generate invalid frequency" 1 $?
check_contains "invalid frequency message" "frequency" err

mkdir -p "path with spaces"
"$BIN" generate sine --frequency 440 --duration 0.01 --sample-rate 8000 --output "path with spaces/tone.wav" >out 2>err
check "path with spaces generate" 0 $?
check_empty "path with spaces keeps stderr clean" err
"$BIN" info "path with spaces/tone.wav" --json >out 2>err
check "path with spaces info" 0 $?
check_json "path with spaces JSON" out

echo "== info =="
"$BIN" info tone.wav --json >out 2>err; check "info --json" 0 $?
check_json "info json" out
python3 - <<'EOF'
import json
info = json.load(open("out"))
assert info["sample_rate"] == 24000, info
assert info["channels"] == 1, info
assert info["frames"] == 48000, info
assert info["duration_seconds"] == 2.0, info
EOF
[ $? -eq 0 ] && echo "ok   info json values" || { echo "FAIL info json values"; failures=$((failures + 1)); }

"$BIN" info tone.wav >out 2>err; check "info text" 0 $?
check_contains "info text has frames" "frames: 48000" out

echo "== analyze =="
"$BIN" analyze tone.wav --json >out 2>err; check "analyze --json" 0 $?
check_json "analyze json" out
python3 - <<'EOF'
import json, math
report = json.load(open("out"))
assert abs(report["peak"] - 0.5) < 1e-6, report
assert abs(report["peak_dbfs"] - (-6.020599913279624)) < 1e-6, report
assert abs(report["rms"] - 0.5 / math.sqrt(2)) < 1e-4, report
assert "zero_crossing_rate" in report, report
assert "energy" in report and "sample_rate" in report, report
EOF
[ $? -eq 0 ] && echo "ok   analyze metrics" || { echo "FAIL analyze metrics"; failures=$((failures + 1)); }

python3 - <<'EOF'
import struct, wave
with wave.open("silence.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(8000)
    w.writeframes(b"\x00\x00" * 2 * 8)
EOF
"$BIN" analyze silence.wav --json >out 2>err; check "analyze silence" 0 $?
python3 - <<'EOF'
import json
report = json.load(open("out"))
assert report["peak_dbfs"] is None, report
assert "zero_crossing_rate" not in report, report
EOF
[ $? -eq 0 ] && echo "ok   analyze null dBFS and mono-only zcr" || { echo "FAIL analyze nulls"; failures=$((failures + 1)); }

echo "== convert =="
"$BIN" convert tone.wav --sample-rate 48000 --channels 2 --format float32 --output out.wav >out 2>err
check "convert resample+stereo+float32" 0 $?
python3 - <<'EOF'
import json
report = json.load(open("out"))
assert report["frames"] == 96000, report
EOF
[ $? -eq 0 ] && echo "ok   convert report frames" || { echo "FAIL convert report frames"; failures=$((failures + 1)); }
"$BIN" info out.wav --json >info2 2>err
python3 - <<'EOF'
import json
info = json.load(open("info2"))
assert info["sample_rate"] == 48000, info
assert info["channels"] == 2, info
assert info["frames"] == 96000, info
EOF
[ $? -eq 0 ] && echo "ok   convert output metadata" || { echo "FAIL convert output metadata"; failures=$((failures + 1)); }

"$BIN" convert tone.wav --output copy.wav >out 2>err
check "convert default pcm16" 0 $?
python3 - <<'EOF'
import wave
with wave.open("copy.wav", "rb") as w:
    assert w.getsampwidth() == 2, w.getsampwidth()
    assert w.getframerate() == 24000, w.getframerate()
    assert w.getnframes() == 48000, w.getnframes()
EOF
[ $? -eq 0 ] && echo "ok   convert defaults decode independently" || { echo "FAIL convert defaults"; failures=$((failures + 1)); }

"$BIN" convert tone.wav --format bogus --output x.wav >out 2>err
check "convert unknown format" 1 $?
check_contains "unknown format message" "format" err

echo "== gain and concat =="
"$BIN" gain tone.wav --db 3 --output louder.wav >out 2>err; check "gain" 0 $?
"$BIN" analyze louder.wav --json >la 2>err
python3 - <<'EOF'
import json
report = json.load(open("la"))
assert abs(report["peak_dbfs"] - (-3.0)) < 0.05, report
EOF
[ $? -eq 0 ] && echo "ok   gain raises peak by 3 dB" || { echo "FAIL gain level"; failures=$((failures + 1)); }

"$BIN" concat tone.wav louder.wav --output joined.wav >out 2>err; check "concat" 0 $?
"$BIN" info joined.wav --json >ji 2>err
python3 - <<'EOF'
import json
info = json.load(open("ji"))
assert info["frames"] == 96000, info
assert info["sample_rate"] == 24000, info
EOF
[ $? -eq 0 ] && echo "ok   concat length and spec" || { echo "FAIL concat"; failures=$((failures + 1)); }

"$BIN" concat tone.wav silence.wav --output mixed.wav >out 2>err
check "concat strict specs" 1 $?
check_contains "concat mismatch message" "spec" err

echo "== overwrite and path protection =="
"$BIN" generate sine --frequency 440 --duration 1 --sample-rate 8000 --output tone.wav >out 2>err
check "refuse existing output" 1 $?
check_contains "overwrite message" "overwrite" err
check_empty "overwrite keeps stdout clean" out
"$BIN" generate sine --frequency 440 --duration 1 --sample-rate 8000 --output tone.wav --force >out 2>err
check "--force overwrites" 0 $?
"$BIN" convert tone.wav --output tone.wav >out 2>err
check "refuse same input/output" 1 $?
check_contains "same path message" "same path" err

echo "== usage errors =="
"$BIN" >out 2>err; check "no command" 2 $?
"$BIN" info >out 2>err; check "missing argument" 2 $?
"$BIN" info missing.wav >out 2>err; check "missing file is processing failure" 1 $?
check_contains "missing file message" "cannot stat" err
check_empty "processing failure keeps stdout clean" out

echo
if [ "$failures" -eq 0 ]; then
    echo "ALL CLI SMOKE TESTS PASSED"
    exit 0
else
    echo "$failures CLI SMOKE TEST(S) FAILED"
    exit 1
fi
