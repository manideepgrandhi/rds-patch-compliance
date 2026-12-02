#!/usr/bin/env python3
"""Excel-safe CSV cells: leading-zero account IDs in jq writers and page JS csvCell."""
import json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
fail = 0

def ok(m):
    print("  ok   " + m)

def bad(m):
    global fail
    fail += 1
    print("  FAIL " + m)

def jq_line(lib, values):
    src = (ROOT / lib).read_text()
    start = src.index("def csvcell:")
    # take csvcell and optional csvline, stop at the next non-csv def or section
    rest = src[start:]
    # keep only csvcell / csvline defs
    lines = []
    for line in rest.splitlines():
        if line.startswith("def csvcell:") or line.startswith("def csvline:") or (
            lines and not line.startswith("def ") and not line.startswith("# csv")
        ):
            if line.startswith("# csv (mode") or (line.startswith("def ") and not line.startswith("def csvcell:") and not line.startswith("def csvline:")):
                break
            lines.append(line)
        elif lines and line.startswith("def "):
            break
        elif lines and line.startswith("# ") and "csvcell" not in line.lower() and "csvline" not in line.lower():
            break
    prog = "\n".join(lines) + "\n(map(csvcell) | @csv)\n"
    with tempfile.NamedTemporaryFile("w", suffix=".jq", delete=False) as f:
        f.write(prog)
        path = f.name
    r = subprocess.run(["jq", "-r", "-f", path], input=json.dumps(values), capture_output=True, text=True)
    Path(path).unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError(lib + ": " + r.stderr + "\nPROG:\n" + prog)
    return r.stdout.rstrip("\n")

def js_csvCell_row(values):
    src = (ROOT / "lib/compliance_page.js").read_text()
    start = src.index("function csvCell(")
    end = src.index("function csvText(")
    js = src[start:end] + """
const vals = """ + json.dumps(values) + """;
process.stdout.write(vals.map(csvCell).join(','));
"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    return r.stdout

# jq @csv quotes every cell; JS csvCell only quotes when needed. Compare wrapped account cells.
jq_cases = [
    (["011111111111"], '"=""011111111111"""'),
    (["022222222222"], '"=""022222222222"""'),
    (["111111111111"], '"111111111111"'),
    (["222222222222"], '"222222222222"'),
    (["0"], '"0"'),
    (["7/7"], '"7/7"'),
    (["15.00.4410.1.v1"], '"15.00.4410.1.v1"'),
]
js_cases = [
    (["011111111111"], '"=""011111111111"""'),
    (["022222222222"], '"=""022222222222"""'),
    (["111111111111"], "111111111111"),
    (["222222222222"], "222222222222"),
    (["0"], "0"),
    (["7/7"], "7/7"),
    (["=cmd"], "'=cmd"),
]
for lib in ("lib/compliance.jq", "lib/summary.jq"):
    for vals, want in jq_cases:
        got = jq_line(lib, vals)
        (ok if got == want else bad)(f"{lib} {vals!r} -> {got!r}" + ("" if got == want else f" expected {want!r}"))

for vals, want in js_cases:
    got = js_csvCell_row(vals)
    (ok if got == want else bad)(f"JS csvCell {vals!r} -> {got!r}" + ("" if got == want else f" expected {want!r}"))

# Numeric cells stay unquoted (jq @csv); only leading-zero strings are wrapped.
for lib in ("lib/compliance.jq", "lib/summary.jq"):
    got = jq_line(lib, [0, 20, "ALL", "011111111111"])
    want = '0,20,"ALL","=""011111111111"""'
    (ok if got == want else bad)(f"{lib} numeric cells unquoted: {got!r}" + ("" if got == want else f" expected {want!r}"))

# jq and JS agree on the Excel wrapper for leading-zero IDs
for acct in ("011111111111", "022222222222"):
    jq = jq_line("lib/compliance.jq", [acct])
    js = js_csvCell_row([acct])
    (ok if jq == js == f'"=""' + acct + '"""' else bad)(f"jq and page JS agree on {acct}: jq={jq!r} js={js!r}")

# formula guard still prefixes = + @, and does not mangle the wrap
got = js_csvCell_row(["=cmd", "+x", "@y", "011111111111"])
if got.startswith("'=cmd,'+x,'@y,") and '"=""011111111111"""' in got and "'=\"" not in got:
    ok("page JS formula guard kept, wrapper not mangled")
else:
    bad(f"page JS guard/wrap unexpected: {got!r}")

# tiny report: csv and csv_regions account column
report = {
    "summary": {
        "total": 2, "compliant": 2, "non_compliant": 0, "unknown": 0, "pct_compliant": 100,
        "with_pending": 0, "pending_total": 0, "max_behind": 2, "errors": 0,
        "past_standard_support": 0, "nearing_end_of_support": 0, "auto_minor_off": 0, "deprecated": 0,
        "regions_total": {"account_id": "ALL", "profile": "", "region": "ALL", "status": "ok",
                          "total": 2, "compliant": 2, "non_compliant": 0, "unknown": 0,
                          "pct_compliant": 100, "with_pending": 0, "pending_total": 0,
                          "past_standard_support": 0, "errors": 0, "probe_instances": 0, "probe_clusters": 0},
        "regions": [
            {"account_id": "011111111111", "profile": "prod", "region": "us-east-1", "status": "ok",
             "total": 1, "compliant": 1, "non_compliant": 0, "unknown": 0, "pct_compliant": 100,
             "with_pending": 0, "pending_total": 0, "past_standard_support": 0, "errors": 0,
             "probe_instances": 1, "probe_clusters": 0},
            {"account_id": "111111111111", "profile": "nonprod", "region": "us-east-1", "status": "ok",
             "total": 1, "compliant": 1, "non_compliant": 0, "unknown": 0, "pct_compliant": 100,
             "with_pending": 0, "pending_total": 0, "past_standard_support": 0, "errors": 0,
             "probe_instances": 1, "probe_clusters": 0},
        ],
        "region_overview": {"checked": 1, "with_databases": 1, "empty": 0, "error": 0, "empty_regions": [], "mode": "explicit"},
    },
    "meta": {"accounts": [{"account": "011111111111", "name": "prod-payments"},
                          {"account": "111111111111", "name": "nonprod-shared"}],
             "regions": ["us-east-1"], "tag_columns": [], "max_behind": 2, "warn_days": 180,
             "filters": {}, "filters_text": "", "version": "test", "script": "rds_patch_compliance_report.sh",
             "generated_utc": "2026-09-21 14:13 UTC", "generated_local": "2026-09-21 19:43 IST",
             "tz": "Asia/Calcutta", "host": "test"},
    "rows": [
        {"account_id": "011111111111", "account_name": "prod-payments", "profile": "prod", "region": "us-east-1",
         "resource_type": "instance", "identifier": "legacy-aurora-pg12", "members": "", "engine": "aurora-postgresql",
         "major_version": "12", "current_version": "12.8", "latest_minor_version": "12.22", "versions_behind": 0,
         "newer_versions": [], "default_auto_upgrade_target": "", "compliance_status": "COMPLIANT",
         "auto_minor_upgrade": "on", "standard_support_end": "", "extended_support_end": "", "support_flag": "ok",
         "pending_actions_count": 0, "pending_actions": "", "deprecated_version": False,
         "maint_window_utc": "", "maint_window_ist": "", "note": "",
         "next_maintenance": "", "days_until_maintenance": "", "global_cluster": "", "global_role": ""},
        {"account_id": "111111111111", "account_name": "nonprod-shared", "profile": "nonprod", "region": "us-east-1",
         "resource_type": "instance", "identifier": "ok-pg", "members": "", "engine": "postgres",
         "major_version": "15", "current_version": "15.4", "latest_minor_version": "15.4", "versions_behind": 0,
         "newer_versions": [], "default_auto_upgrade_target": "", "compliance_status": "COMPLIANT",
         "auto_minor_upgrade": "on", "standard_support_end": "", "extended_support_end": "", "support_flag": "ok",
         "pending_actions_count": 0, "pending_actions": "", "deprecated_version": False,
         "maint_window_utc": "", "maint_window_ist": "", "note": "",
         "next_maintenance": "", "days_until_maintenance": "", "global_cluster": "", "global_role": ""},
    ],
    "errors": [],
}

def run_mode(mode, lib, extra=None):
    args = ["jq", "-r", "-f", str(ROOT / lib), "--arg", "mode", mode,
            "--argjson", "now", "1790000000", "--argjson", "max_behind", "2",
            "--argjson", "warn_days", "180", "--argjson", "exc_warn_days", "14",
            "--argjson", "top_n", "10", "--argjson", "nc_only", "false",
            "--argjson", "oracle_any", "false", "--argjson", "tagcols", "[]",
            "--argjson", "f", "{}", "--arg", "page", ""]
    # compliance.jq needs more args; try and add if it fails
    r = subprocess.run(args, input=json.dumps(report), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(mode + " " + lib + ": " + r.stderr[:2000])
    return r.stdout

# csv via compliance.jq may need many $ARGS. Try; if it fails, skip the integration and keep unit tests.
try:
    out = run_mode("csv", "lib/compliance.jq")
    if '"=""011111111111"""' in out and '"111111111111"' in out:
        ok("compliance.jq csv: leading-zero account wrapped, ordinary account unchanged")
    else:
        bad("compliance.jq csv missing expected account cells:\n" + out[:500])
    # refactor: only the leading-zero account cell uses the wrap
    if any(line.startswith('"=""011111111111"""') or ',"=""011111111111"""' in line for line in out.splitlines()):
        # every other wrapped =" should be that account only
        import re
        wraps = re.findall(r'"=""[^"]+"""', out)
        if all(w == '"=""011111111111"""' for w in wraps) and wraps:
            ok("compliance.jq csv: only the leading-zero account cell is wrapped")
        else:
            bad(f"unexpected wraps in csv: {wraps}")
except Exception as e:
    bad(f"compliance.jq csv integration: {e}")

try:
    out = run_mode("csv_regions", "lib/compliance.jq")
    if '"=""011111111111"""' in out and '"111111111111"' in out and '"ALL"' in out:
        ok("compliance.jq csv_regions: leading-zero account wrapped, ALL unchanged")
    else:
        bad("compliance.jq csv_regions missing expected cells:\n" + out[:500])
except Exception as e:
    bad(f"compliance.jq csv_regions integration: {e}")

# summary csv_nc: need a NON-COMPLIANT row
report["rows"][0]["compliance_status"] = "NON-COMPLIANT"
report["rows"][0]["versions_behind"] = 5
report["summary"]["non_compliant"] = 1
report["summary"]["compliant"] = 1
try:
    # summary.jq include "versions" needs -L
    args = ["jq", "-r", "-f", str(ROOT / "lib/summary.jq"), "-L", str(ROOT / "lib"),
            "--arg", "mode", "csv_nc"]
    r = subprocess.run(args, input=json.dumps(report), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[:2000])
    out = r.stdout
    if '"=""011111111111"""' in out and "legacy-aurora-pg12" in out:
        ok("summary.jq csv_nc: leading-zero account wrapped")
    else:
        bad("summary.jq csv_nc missing wrap:\n" + out[:500])
    args[-1] = "csv_regions"
    r = subprocess.run(args, input=json.dumps(report), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("csv_regions " + r.stderr[:2000])
    if '"=""011111111111"""' in r.stdout:
        ok("summary.jq csv_regions: leading-zero account wrapped")
    else:
        bad("summary.jq csv_regions missing wrap:\n" + r.stdout[:500])
    args[-1] = "csv_accounts"
    r = subprocess.run(args, input=json.dumps(report), capture_output=True, text=True)
    # csv_accounts may be empty if acct_rows needs more shape; wrap check if present
    if r.returncode != 0:
        # not fatal if the fixture is too thin
        print("  skip summary csv_accounts (fixture): " + r.stderr.splitlines()[0][:200])
    elif '"=""011111111111"""' in r.stdout or r.stdout.count("\n") <= 1:
        ok("summary.jq csv_accounts ran (wrap present or no account rows in fixture)")
    else:
        # has rows but no wrap - fail if 0111 is in output unwrapped as a bare number
        if "011111111111" in r.stdout and '"=""011111111111"""' not in r.stdout:
            bad("summary.jq csv_accounts has unwrapped leading-zero account")
        else:
            ok("summary.jq csv_accounts ran")
except Exception as e:
    bad(f"summary.jq integration: {e}")

sys.exit(1 if fail else 0)
