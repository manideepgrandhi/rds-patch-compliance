#!/usr/bin/env bash
# Reject jq 1.6 reserved variable names and compile every lib/*.jq file with jq 1.6.
# jq 1.7 accepts `$label` as a variable; jq 1.6 does not ("label" is a keyword), which
# is the version this tool requires and the one on typical Amazon Linux / RHEL jump boxes.
# Usage: tests/check_jq16.sh
#        JQ_1_6=/path/to/jq-1.6 tests/check_jq16.sh
# Sourced from tests/run_tests.sh so findings count in the main suite.
# shellcheck disable=SC2016  # jq programs are single-quoted
set -uo pipefail
_JQ16_STANDALONE=0
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    _JQ16_STANDALONE=1
    PASS=0; FAIL=0
    ok()  { PASS=$((PASS + 1)); printf '  ok   %s\n' "$1"; }
    bad() { FAIL=$((FAIL + 1)); printf '  FAIL %s\n' "$1"; }
fi
_CHECK_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
_REPO="$(cd -- "$_CHECK_DIR/.." && pwd -P)"
_LIB="$_REPO/lib"

# jq 1.6 keywords that cannot be used as $variable / --arg names.
_JQ16_RESERVED='label|break|as|def|elif|else|end|if|then|and|or|reduce|foreach|try|catch|import|include|module|__loc__'

# Strip comments (best-effort: # to end of line) then flag reserved $names and --arg names.
_scan_reserved() {
    local f="$1" hits
    hits="$(python3 - "$f" "$_JQ16_RESERVED" <<'PY'
import re, sys
path, words = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
out = []
# Drop full-line and trailing comments so documentation of the old name is allowed.
# Strings that contain # are rare in this repo's jq and jq snippets; those would be over-stripped.
bare = []
for i, line in enumerate(text.splitlines(), 1):
    # keep shebang
    if line.startswith("#!"):
        code = line
    else:
        code = re.sub(r"#.*$", "", line)
    bare.append((i, code))
pat_var = re.compile(r"(?<![A-Za-z0-9_])\$(" + words + r")(?![A-Za-z0-9_])")
pat_arg = re.compile(r"--arg(?:json)?\s+(" + words + r")(?![A-Za-z0-9_])")
for i, code in bare:
    for m in pat_var.finditer(code):
        out.append(f"{path}:{i}: ${m.group(1)}")
    for m in pat_arg.finditer(code):
        out.append(f"{path}:{i}: --arg {m.group(1)}")
print("\n".join(out))
PY
    )"
    if [[ -n "$hits" ]]; then
        bad "jq 1.6 reserved names in ${f##*/}"
        printf '%s\n' "$hits" | sed 's/^/       /'
        return 1
    fi
    ok "jq 1.6 reserved names: ${f##*/}"
}

echo "  -- reserved jq 1.6 names"
for f in "$_LIB"/*.jq "$_REPO"/rds_patch_compliance_report.sh "$_REPO"/rds_patch_compliance_summary.sh; do
    _scan_reserved "$f"
done

_find_jq16() {
    local c ver
    for c in "${JQ_1_6:-}" /workspace/tools/jq-1.6 "$_REPO/tools/jq-1.6"; do
        [[ -n "$c" && -x "$c" ]] || continue
        ver="$("$c" --version 2>&1 || true)"
        if [[ "$ver" == jq-1.6* ]]; then
            printf '%s' "$c"
            return 0
        fi
    done
    if command -v jq >/dev/null 2>&1; then
        c="$(command -v jq)"
        ver="$("$c" --version 2>&1 || true)"
        if [[ "$ver" == jq-1.6* ]]; then
            printf '%s' "$c"
            return 0
        fi
    fi
    return 1
}

_is_compile_error() {
    local rc="$1" err="$2"
    # jq 1.6 exits 3 on a compile/syntax error; runtime errors on dummy input are exit 5.
    if [[ "$rc" == 3 ]]; then return 0; fi
    grep -qE 'compile error|syntax error' "$err" 2>/dev/null
}

_compile() {
    local name="$1" err rc
    shift
    err="$(mktemp "${TMPDIR:-/tmp}/jq16_compile.XXXXXX")"
    rc=0
    "$@" >/dev/null 2>"$err" || rc=$?
    if _is_compile_error "$rc" "$err"; then
        bad "jq 1.6 compile: $name"
        sed 's/^/       /' "$err" | tail -8
        rm -f -- "$err"
        return 1
    fi
    ok "jq 1.6 compile: $name"
    rm -f -- "$err"
}

JQ16="$(_find_jq16 || true)"
if [[ -z "$JQ16" ]]; then
    echo "  skip jq 1.6 compile (set JQ_1_6 to the jq 1.6 binary; looked in /workspace/tools/jq-1.6)"
    # Reserved-name scan already ran; compile is skipped only when the binary is absent.
else
    echo "  -- compile with $JQ16 ($("$JQ16" --version 2>&1))"
    _LIBDIR="$_LIB"
    _compile "lib/versions.jq" "$JQ16" -n -L "$_LIBDIR" -f "$_LIBDIR/versions.jq"
    _compile "lib/merge.jq" "$JQ16" -n -L "$_LIBDIR" --argjson mb 2 --argjson oal false -f "$_LIBDIR/merge.jq"
    _compile "lib/summary.jq" "$JQ16" -n -L "$_LIBDIR" --arg mode text --arg version test -f "$_LIBDIR/summary.jq"
    _compile "lib/alert_email.jq" "$JQ16" -n -L "$_LIBDIR" --arg mode text --arg host h --arg tool t --arg when w -f "$_LIBDIR/alert_email.jq"
    _compile "lib/compliance.jq" "$JQ16" -n -L "$_LIBDIR" \
        --arg mode json --argjson now 0 --argjson max_behind 2 --argjson warn_days 180 --argjson exc_warn_days 14 \
        --argjson top_n 10 --argjson nc_only false --argjson oracle_any false \
        --argjson tagcols '[]' --argjson f '{}' --argjson acct_names '{}' \
        -f "$_LIBDIR/compliance.jq"
    _compile "merge --arg lbl snippet" "$JQ16" -n --argjson i 0 --arg lbl sample.json '{i: $i, label: $lbl, d: .}'
fi

if ((_JQ16_STANDALONE)); then
    echo
    echo "passed: $PASS  failed: $FAIL"
    (( FAIL == 0 ))
fi
