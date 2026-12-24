# AGENTS.md - rds-patch-compliance

Notes for coding agents (and people) changing this repository. Owner: Manideep Grandhi.

## What this repo is

`rds_patch_compliance_report.sh` (currently v1.9.1) is a **read-only** patch compliance report for AWS databases. For every Aurora cluster, RDS instance, Multi-AZ DB cluster, DocumentDB cluster and Neptune cluster it counts the valid minor upgrade targets RDS lists for the current version and marks the server COMPLIANT (at most `max_behind`, default 2), NON-COMPLIANT or UNKNOWN. It also flags end of standard support, auto minor upgrade off and pending maintenance. Output: text, CSV, JSON and a single-file HTML report, plus optional e-mail and webhook alerts.

A second script, `rds_patch_compliance_summary.sh`, runs the full report and shows only the totals and the NON-COMPLIANT / UNKNOWN servers. Both scripts read the same settings file.

- **Read-only.** Only read-only AWS CLI calls (`describe-*`, `sts get-caller-identity`, optional `iam list-account-aliases`, `ec2 describe-regions`). It never connects to a database and never changes anything in AWS.
- Bash 4.4+, jq 1.6+ and AWS CLI v2. Meant for AWS CloudShell / a Linux jump box; `--merge` of `--save-data` files also works offline in Git Bash.
- All settings live in one file, `rds_patch_compliance_report.conf`. The scripts and `lib/` hold no setting values; a missing setting stops the run before any AWS call.

## Repository layout

| Path | What it owns |
|---|---|
| `rds_patch_compliance_report.sh` | Full report: CLI, conf and exceptions loading, AWS calls, output files, e-mail, webhooks, `--save-data`, `--merge`, `--dry-run`, `--alert-test`. Version in `SCRIPT_VERSION`. |
| `rds_patch_compliance_summary.sh` | Summary report: runs the full report for its JSON, then renders with `lib/summary.jq`. Same `SCRIPT_VERSION`. |
| `rds_patch_compliance_report.conf` | The one settings file (`key = value`), loaded automatically; `--config FILE` uses another complete copy. |
| `compliance_exceptions.conf` | Approved exceptions: `account_id \| identifier \| expires \| reason` (legacy 5-field lines with scope `patch` still work). Ships with one commented example, so no exception is active. |
| `lib/compliance.jq` | Compliance evaluation (versions behind, status, exceptions) and text, CSV, JSON, HTML rendering. |
| `lib/versions.jq` | Version parsing and minor-upgrade candidate selection (Oracle patch lines). Shared copy with the sibling tools RDS_Pending_Maintenance and RDS_Patch_Runner. |
| `lib/compliance_page.js` | Interactive HTML report: Patch compliance and Pending maintenance tabs, filters, cards, CSV export. |
| `lib/merge.jq` | `--merge`: combines `--save-data` files. |
| `lib/summary.jq` | Summary rendering (text, HTML, CSVs, alert). |
| `lib/alert_email.jq` | Alert e-mail body: "What to do" box, NON-COMPLIANT / UNKNOWN tables, errors, exception servers box. |
| `README.md` | Short user guide; "What's new" table at the bottom. |
| `EXAMPLES.md` | Usage examples with sample output. |
| `REFERENCE.md` | Full reference: engines, rule, Oracle, exceptions, options, IAM, alerts, settings file, tests. |
| `AGENTS.md` | This file. |
| `SKILLS.md` | Step-by-step repeatable tasks. Agents should follow it. |
| `CHANGELOG.md`, `whats-new/` | Older release notes and a What's new Pages site. Do not update them. |
| `docs/` | `ARCHITECTURE.md` (written for v1.6.0, so parts may be older than the code) and README screenshots. |
| `samples/` | Sample output from the test mock (fake accounts `111111111111` and `222222222222`). |
| `tests/` | `run_tests.sh` and `run_summary_tests.sh` (Linux suites), mock AWS CLI (`tests/mock/aws`), browser, jq 1.6 and AWS CLI checks. |
| `.github/workflows/release.yml` | On a `v*` tag: builds `rds-patch-compliance.zip` + `.sha256` and publishes the release. |
| `.github/workflows/pages.yml` | Builds the old What's new Pages site. |

The release zip holds only runtime files: both scripts, `lib/`, both `.conf` files, `README.md` and `LICENSE`.

## Data flow

1. Read the conf (or `--config FILE`) and the exceptions file (`--exceptions FILE`, else `compliance_exceptions.conf` next to the script); CLI options override the conf for one run.
2. Collect: read-only AWS calls per profile and region (region discovery probes first when `all_regions = yes`); engine versions and pending maintenance are read too.
3. Evaluate: `lib/compliance.jq` with `lib/versions.jq` counts versions behind, sets each status and applies exceptions.
4. Render: the same rows feed the text, CSV, JSON, HTML and alert e-mail / webhook outputs. The summary script renders the same JSON with `lib/summary.jq`.
5. Offline: `--save-data` in each account, then `--merge` joins the files with no AWS calls.

## Standing rules for changes

- **Plan first.** Give a plan of 5 lines or fewer in plain DBA terms and wait for "go" before editing any file.
- **Show before building.** For report, e-mail or UI changes, show a sample output from mock data first.
- **PRs only.** Every change, docs included, goes through a PR. Related features go in one PR. Never push to `main`; never merge or release without explicit approval. Tag only when told "release".
- **No deletions** of files, branches or folders without explicit approval of the exact list.
- **Commit as Manideep Grandhi**, never as a bot.
- **Report rules:** no hardcoded values (all settings in the conf); current conditions only; print full output paths; Excel-safe CSV (`7/7` must not become a date, account IDs keep leading zeros); no region noise at the top.
- **Docs: keep Markdown minimal.** Keep `README.md` (with the "What's new" table at the bottom, one row per release), `EXAMPLES.md`, this short `AGENTS.md` and `SKILLS.md`. Do not update `CHANGELOG.md` or the `whats-new/` Pages site, and do not create What's new pages. Release notes go only in the README "What's new" table and the GitHub release notes.
- **jq 1.6 compatibility:** do not use `$label` as a jq variable name (reserved in jq 1.6).
- **Read-only stays read-only.**

## Testing

Test on **Linux only**.

```bash
bash tests/run_tests.sh            # full report; add -k to keep the temp dir
bash tests/run_summary_tests.sh    # summary script
bash tests/validate_cli.sh         # AWS CLI syntax, mock shapes, paging and discovery against local fake endpoints
bash tests/check_jq16.sh           # lib/*.jq compiles with jq 1.6
```

- The suites use the mock AWS CLI, fake credentials and a dead local endpoint, so they never call real AWS. They refuse to run if `aws` on PATH is not the mock, or if the shipped `compliance_exceptions.conf` has an uncommented entry.
- The suites run a copy of the tool with `tests/fixtures/test_defaults.conf`; the shipped conf is tested separately.
- Browser checks need node, `puppeteer-core` (on `NODE_PATH`) and Chrome; otherwise they are skipped.
- The last line prints `passed: N  failed: M`.
