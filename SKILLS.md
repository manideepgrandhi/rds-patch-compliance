# SKILLS.md - rds-patch-compliance

Repeatable tasks for this repository. The rules in [AGENTS.md](AGENTS.md) apply to every task: plan first and wait for "go", PRs only, no merge or release without approval, no deletions without approval, commit as Manideep Grandhi.

## 1. Add or change a conf setting

1. Plan the change in 5 lines or fewer and wait for "go". For a report, e-mail or UI change, show a mock sample first (task 3).
2. **Settings file:** add or change the key in `rds_patch_compliance_report.conf`, with a `##` note saying what it does, the allowed values and what an empty value means.
3. **Both scripts:** `rds_patch_compliance_report.sh` and `rds_patch_compliance_summary.sh` read the same file. In each script that uses the key:
   - add it to `REQUIRED_KEYS` and read it in `load_config`, and validate it in `validate`;
   - add a CLI option in `parse_args` and a help line in `usage`, if it should be overridable for one run.
4. **Logic and output:** if the rule or output changes, change `lib/compliance.jq`; if the HTML report shows it, `lib/compliance_page.js`; if the e-mail shows it, `lib/alert_email.jq`; if the summary shows it, `lib/summary.jq`.
5. **Docs:** update `README.md` (most-used settings, if relevant) and `EXAMPLES.md` (new example with sample output). Do not update `CHANGELOG.md` or `whats-new/`.
6. **Tests:** add cases to `tests/run_tests.sh` (and `tests/run_summary_tests.sh` if the summary uses it). The suites copy `tests/fixtures/test_defaults.conf` as the tool's conf, so a new required key must be added there too, or every test run stops with "missing required setting(s)".
7. Run the suites in task 4. Make a dry run with the shipped conf to see it loads: `./rds_patch_compliance_report.sh --dry-run`.
8. Open a PR and report the test counts.

## 2. Update exception handling

Format (`compliance_exceptions.conf`, `exceptions =` in the conf, or `--exceptions FILE`): one entry per line, all 4 fields required:

```text
account_id | identifier | expires | reason
```

- `expires`: `YYYY-MM-DD` (UTC), the last day it applies.
- Legacy 5-field lines with scope `patch` (`account_id | identifier | patch | expires | reason`) are still accepted; any other scope (`backup`, `patch,backup`, ...) is rejected.
- A bad line, unknown value or duplicate account + identifier stops the run with `file:line`.

Where the logic lives:

1. `load_exceptions` in `rds_patch_compliance_report.sh` reads and checks the file and builds the JSON list, before any AWS call. The summary script passes `--exceptions` through to the full report.
2. `lib/compliance.jq` matches and applies entries: `exc_list`, `exc_on`, `exc_left`, `exc_find`, `exc_eval`, `exc_unmatched`, `exc_counts`, `exc_apply`, `exc_label`, `exc_cols`.
3. `lib/compliance_page.js` shows exceptions in the HTML report; `lib/alert_email.jq` builds the exception servers box.

Rules from the shipped file (v1.9.1):

- Matched and not expired: shown as "Compliant (exception)" and counted as compliant in every %. The real status is kept (`actual_status`).
- Flags: "expiring soon" (`exception_warn_days`, default 14 days or less) and "no longer needed" (the server is already compliant).
- Expired: evaluated normally and flagged "exception expired".
- Exceptions are applied when the report is built; `--save-data` files never change.
- The shipped `compliance_exceptions.conf` must stay comments-only (one commented example), or the test suite refuses to run.

Steps: plan and wait for "go"; show a mock sample; change the files above; keep the `compliance_exceptions.conf` comments, `REFERENCE.md` (Compliance exceptions) and `EXAMPLES.md` accurate; add tests (exceptions are checked in `tests/run_tests.sh` and `tests/browser_exceptions.js`); run the suites; open a PR.

## 3. Make a local mock report and alert e-mail for review

Use the mock AWS CLI, so no real AWS account is touched. Write output outside the repo.

```bash
cd /path/to/rds-patch-compliance
OUT=/workspace/rpc-review-mock; mkdir -p "$OUT/bin" "$OUT/reports"
cp tests/mock/aws "$OUT/bin/aws"
sed -e 's#^output_dir = .*#output_dir = '"$OUT"'/reports#' -e 's#^log_file = .*#log_file =#' \
    rds_patch_compliance_report.conf > "$OUT/review.conf"
PATH="$OUT/bin:$PATH" MOCK_SCENARIO=fleet \
  ./rds_patch_compliance_report.sh --config "$OUT/review.conf" -F html,csv,txt
./rds_patch_compliance_summary.sh --config "$OUT/review.conf" -F txt   # summary, same mock
ls "$OUT/reports"
```

- The mock uses fake accounts `111111111111` and `222222222222`. `MOCK_SCENARIO` values are listed at the top of `tests/mock/aws`: `fleet` (default), `empty`, `lookupfail`, `nolc`, `lcfail`, `accessdenied`, `badcreds`, `large`, `oracle`, `global`, `discover`.
- To show exceptions, copy `compliance_exceptions.conf` to `$OUT/exceptions.conf`, add uncommented lines there, and pass `--exceptions "$OUT/exceptions.conf"`. Do not edit the shipped file.
- To review the e-mail without sending it, look at how `tests/run_tests.sh` captures mail with its local mail stub, or open `samples/sample_alert_email.html`.
- Show the HTML report and e-mail as screenshots or sample text before building the change.

## 4. Run and extend the Linux test suite

```bash
bash tests/run_tests.sh                 # -k keeps the temp output dir
bash tests/run_summary_tests.sh
bash tests/validate_cli.sh              # needs the real AWS CLI v2
bash tests/check_jq16.sh
```

- Linux only for this tool.
- Browser checks need node, Chrome and `puppeteer-core` on `NODE_PATH` (for example `NODE_PATH=/home/box/.local/lib/node_modules`); otherwise they are skipped, which hides UI problems. Check the log for "skip" lines.
- Adding a test: follow the existing helpers in `tests/run_tests.sh`. Mock data comes from `tests/mock/aws`.
- The suites check that no file is written into the tool folder.
- Read the last line of each suite: `passed: N  failed: M`.

## 5. Cut a new release

Only when Manideep says "release".

1. Check the merged changes since the last tag: `git log --oneline vLAST..origin/main`.
2. On a branch such as `release/vX.Y.Z`, make the version bump PR:
   - `SCRIPT_VERSION="X.Y.Z"` in `rds_patch_compliance_report.sh` and `rds_patch_compliance_summary.sh`;
   - the version in the README title line (`rds_patch_compliance_report.sh` (vX.Y.Z)), the conf header and any other mention of the current release;
   - a new row at the bottom of the README "What's new" table: version, date, features;
   - do not change `CHANGELOG.md` or `whats-new/`. Leave older "What's new" rows as they are.
3. Run the suites in task 4, open the PR, and wait for merge approval.
4. After the merge, with approval: `git checkout main && git pull --ff-only`, then
   `git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin vX.Y.Z`.
5. The tag starts `.github/workflows/release.yml`, which builds `rds-patch-compliance.zip` and its `.sha256` and publishes the GitHub release. Check it with `HOME=/home/box gh release view vX.Y.Z`.
6. Remind Manideep to install the new version on the jump box.
