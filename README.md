# Proofpoint ZenGuide Reporting Starter

This repository teaches you how to turn Proofpoint ZenGuide phishing-event data into an aggregate Excel report. You can run the same core logic from a terminal or AWS Lambda. The project is deliberately small enough to read end to end, but it demonstrates real production concerns: bearer authentication, pagination, validation, privacy, testing, secret storage, encryption, and scheduled cloud execution.

> Important: the offline code and tests work without Proofpoint or AWS access. A live Proofpoint request, reconciliation against your ZenGuide tenant, and an AWS deployment still require your organization's credentials, approvals, and configuration.

## What you will be able to explain

After working through this repository, you should be able to:

- describe an HTTP request as method + URL + headers + query parameters;
- explain how a JWT becomes a bearer-authentication header without being printed or committed;
- follow a paginated API response page by page;
- distinguish event rows, distinct identifiable users, and masked/missing-identifier rows;
- trace a local command from `main.py` through the client and reporting code to an `.xlsx` file;
- explain how mocks let tests prove request behavior without contacting Proofpoint;
- trace the AWS path from EventBridge Scheduler through Lambda, Secrets Manager, KMS, and S3;
- identify what must be verified before the output can be treated as an authoritative business report;
- extend the program safely instead of guessing where to add code.

## Start here

Want to practice adding a field? Follow [the attribute-to-Excel walkthrough](#add-an-api-attribute-and-preview-it-in-excel). It runs offline with synthetic rows.

For a meeting or live pilot walkthrough, use the [start-to-finish API rehearsal](docs/api-pilot-rehearsal.md). It includes a runnable Mac example and traces the token from the local prompt or AWS secret to the same Proofpoint request.

Start with the [Proofpoint API and schema lab](docs/api-schema-lab.md) if you want to understand the request, `data`, `attributes`, and the JWT before using a live tenant.

Work through the [hands-on Mac learning lab](docs/mac-learning-lab.md) to generate an Excel report from two synthetic API pages, test a failed run, and walk through the dashboard design.

1. Complete the installation below.
2. Run the test suite. This is safe and makes no live Proofpoint or AWS calls.
3. Run `api_lab.py` without `--send` and explain the URL it prints.
4. Read [the mastery guide](docs/mastery-guide.md) while following the code in your editor.
5. Only after you have an approved JWT, run the one-row `probe` against a known campaign.
6. Reconcile one generated report against the ZenGuide UI before scheduling anything.

## Project status

| Capability | Status | What that means |
|---|---|---|
| HTTP practice lab | Implemented | It prepares a synthetic httpbin request offline; `--send` deliberately makes a public practice call. |
| Proofpoint request construction | Implemented and unit-tested | Regional URLs, bearer header, filters, limits, timeout, redirects, response status, and response shape are tested with mocks. |
| Pagination | Implemented and unit-tested | Pages are requested in order, empty middle pages are rejected, and a 100-page default safety bound prevents an endless pull. |
| Aggregate Excel workbook | Implemented and integration-tested | The full pull is validated before the workbook is created. No raw event rows are written. |
| Local CLI | Implemented and tested | `probe` and `report` are exercised without a live token. |
| Lambda adapter | Implemented and tested with mocks | Secret retrieval and KMS-encrypted S3 upload arguments are verified locally. |
| Live Proofpoint tenant | **Not verified here** | Confirm the current contract, fields, limits, tenant region, token permission, and results in your own tenant. |
| AWS deployment | **Terraform pilot included** | Creates Lambda, private KMS-encrypted S3 storage, IAM roles, logs, and a schedule that starts disabled. Supply an existing Secrets Manager secret. Live AWS verification is pending. |
| Business metric approval | **Pending** | The code reports counts. Your reporting owner must approve campaign identity, event meanings, denominators, cutoffs, and masked-identity treatment. |

The public [Proofpoint reporting documentation](https://proofpoint.securityeducation.com/api/reporting/documentation/) and [OpenAPI schema](https://proofpoint.securityeducation.com/api/reporting/openapi.yaml) describe the endpoint, authentication, filters, and response fields. Confirm the credential and actual results with an approved probe in your own tenant.

## Architecture in 60 seconds

```text
LOCAL

terminal ──> main.py ──> ProofpointClient ──HTTPS GET──> ZenGuide Results API
                           │
                           └──all validated rows──> report.py ──> local .xlsx

AWS

EventBridge Scheduler ──> aws_handler.lambda_handler
                               │
                               ├──GetSecretValue──> Secrets Manager ──> JWT
                               ├──ProofpointClient──> ZenGuide Results API
                               ├──report.py──> Lambda /tmp/report.xlsx
                               └──PutObject + SSE-KMS──> private S3 bucket
```

The entry point changes, but `ProofpointClient` and `write_report()` stay the same. That separation is the main architectural idea: interfaces handle terminal/AWS details; shared modules handle API and report behavior.

## Install on macOS

Use Python 3.10 or newer. The project is currently exercised with Python 3.12. A virtual environment keeps these dependencies separate from the rest of your computer; see Python's official [virtual-environment guide](https://docs.python.org/3/tutorial/venv.html).

Open Terminal and run these commands in zsh (the standard Mac shell) or Bash. If you already cloned the repo, open that folder and start at `python3 --version`.

```bash
git clone https://github.com/issa402/josspopro.git
cd josspopro
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Use `source .venv/bin/activate` again whenever you open a new Terminal window for this project. You can also run `./.venv/bin/python` directly.

## Prove the project works offline

```bash
python -m unittest discover -s tests -v
coverage run -m unittest discover -s tests
coverage report
ruff check .
ruff format --check .
```

The coverage configuration fails below 80%. Tests replace network and AWS calls with mocks, use synthetic `.test` email addresses, and create temporary workbooks that are removed automatically.

## Lab 1: inspect an HTTP request

This first command opens no network connection:

```bash
python api_lab.py
```

Expected shape:

```text
GET https://httpbin.org/get?campaign=Practice+Campaign&page=1
```

`requests.Request(...).prepare()` performs URL encoding without sending. Add `--send` only when you want to call the public [httpbin practice service](https://httpbin.org/):

```bash
python api_lab.py --send
```

Never put a Proofpoint JWT, real employee address, or company campaign name in this lab.

## Lab 2: make one approved Proofpoint probe

Obtain the exact tenant region, exact campaign name, and a Results API JWT through your organization's approved process. Then run:

```bash
python main.py probe --region US --campaign "Exact campaign name"
```

Use `--region US` if your ZenGuide tenant is in the US. Your Mac’s location does not determine which API host to use. The other supported codes are `EU`, `AP`, `CA`, and `IN`. Paste the JWT alone at the hidden prompt. The client adds `Bearer`. A successful probe prints a row count and whether another page exists.

## Lab 3: generate the workbook

```bash
python main.py report --region US --campaign "Exact campaign name"
```

The default output is `output/campaign-report.xlsx`. Choose another path with:

```bash
python main.py report --region US --campaign "Exact campaign name" --output output/pilot.xlsx
```

Before sharing it, compare its counts with the approved ZenGuide view for the same campaign, population, and cutoff. A technically successful download is not proof that the business definition is correct.

## Add an API attribute and preview it in Excel

**Add a returned field in [report.py](report.py)** if Proofpoint already includes it under each row's `attributes`. The API client already passes the whole row through. Change [proofpoint_client.py](proofpoint_client.py) when the vendor requires a different endpoint or query parameter to return the data. To add fake records or values for practice, edit [examples/phishing-page.json](examples/phishing-page.json), under each row's `attributes`.

For example, the fixture has `"bounced": true`, `false`, `null`, and an omitted `bounced` key. Follow the Phishing operation's response schema to `phishing_response` → `data.items` → `attributes` → `Phishing` to check the documented type and meaning. [Proofpoint OpenAPI schema](https://proofpoint.securityeducation.com/api/reporting/openapi.yaml)

```python
bounced = attributes.get("bounced")
if bounced is True:
    print("This event row is explicitly flagged as bounced.")
```

The lookup belongs after `_add_event()` validates `attributes` in `report.py`. Use `is True` so the text `"false"` cannot accidentally count as a bounce. `.get()` returns `None` for both null and missing values. Use `"bounced" in attributes` if you need to distinguish those two cases.

**To ship a “Bounced event rows” column**, add a per-event-type bounce counter to `State` and initialize it in `summarize_events()`. Update it in `_add_event()` only when the flag is `True`, carry it through both return branches, and expose the count on each `EventMetric`. Then add `"Bounced event rows"` to the workbook header and write `sheet.write_number(row_number, 4, metric.bounced_rows)` in the workbook loop. The zero-based column index 4 means Excel column E. Test with true, false, null, missing, and string values in [tests/test_report.py](tests/test_report.py). This counts rows, so repeated events may count more than once.

### Run the mock Excel demo on your Mac

The project already has a [full HTTP-mock rehearsal](docs/api-pilot-rehearsal.md#4-run-the-whole-flow-without-an-account). This shorter example lets you try the new field and create an Excel workbook without a JWT. It calls the existing report writer for **Campaign Summary** and writes a separate **Attribute Preview** workbook with the extra count. The production workbook layout stays the same.

From the repo root after [macOS setup](#install-on-macos), paste:

```zsh
source .venv/bin/activate
python - <<'PY'
import json
from pathlib import Path
from unittest.mock import Mock

import xlsxwriter

from report import write_report

rows = json.loads(Path("examples/phishing-page.json").read_text(encoding="utf-8"))["data"]
client = Mock()
client.iter_events.return_value = iter(rows)
summary_path = write_report(client, "Practice Campaign", Path("output/mock-summary.xlsx"))

bounced_rows = sum(row["attributes"].get("bounced") is True for row in rows)
preview_path = Path("output/mock-attribute-preview.xlsx")
with xlsxwriter.Workbook(str(preview_path)) as book:
    sheet = book.add_worksheet("Attribute Preview")
    sheet.set_column("A:A", 26)
    sheet.write_string(0, 0, "Bounced event rows")
    sheet.write_number(0, 1, bounced_rows)  # B1 in Excel

print(f"{summary_path}, {preview_path}")
print(f"Bounced event rows: {bounced_rows}")
PY
open output/mock-summary.xlsx output/mock-attribute-preview.xlsx
```

In the summary, **Email Click** has **3 event rows, 1 identifiable user, and 1 masked row**. In the preview, **B1 is 1**, because exactly one fixture row has `"bounced": true`. Try setting a second fixture row to `true` and rerun. The preview should show **2** while the event-row totals stay the same.

## What each file does

| File | Role | Read it to learn |
|---|---|---|
| `api_lab.py` | Safe HTTP practice program | Request preparation, URL encoding, optional sending, status checking, JSON parsing. |
| `main.py` | Local command-line entry point | `argparse`, hidden input with `getpass`, dependency wiring, choosing `probe` or `report`. |
| `proofpoint_client.py` | API adapter | Regional hosts, immutable configuration, bearer auth, query parameters, timeouts, response validation, generators, pagination. |
| `report.py` | Transformation and Excel service | Immutable data classes, validation, aggregation, deduplication, masked IDs, XlsxWriter. |
| `aws_handler.py` | AWS Lambda adapter | Event validation, environment variables, Secrets Manager, `/tmp`, S3 upload, KMS encryption. |
| `tests/test_proofpoint_client.py` | Client unit tests | Patching `requests.get`, simulating failures, checking request arguments and page order. |
| `tests/test_report.py` | Report unit/integration tests | Synthetic events, business-rule edge cases, real temporary XLSX output, all-or-nothing behavior. |
| `tests/test_main.py` | CLI orchestration tests | Replacing user input, client construction, report calls, and printed results. |
| `tests/test_aws_handler.py` | Lambda adapter tests | Fake AWS clients, fake secrets, encrypted-upload assertions. |
| `requirements.txt` | Runtime dependencies | Packages needed locally or in a Lambda deployment package. |
| `requirements-dev.txt` | Developer dependencies | Runtime packages plus coverage and lint tools. |
| `pyproject.toml` | Tool policy | Coverage threshold and Ruff lint/format settings. |
| `.gitignore` | Privacy and repository hygiene | Keeps virtual environments, caches, secrets, generated output, and workbooks out of Git. |

Read the inline comments in [terraform/lambda.tf](terraform/lambda.tf) next to [aws_handler.py](aws_handler.py). Follow `PROOFPOINT_SECRET_ID` from the Terraform environment settings to the Python function that reads the secret. Then follow the call to [report.py](report.py) to see where the workbook is written. For the full code tour and terminology, use the [mastery guide](docs/mastery-guide.md).

## The report's numbers

For each event type, the workbook contains:

- **Event rows:** every event row, including repeats by one person.
- **Distinct identifiable users:** case-insensitive unique, non-masked email identifiers within that event type.
- **Masked or missing ID rows:** rows whose identifier is absent, blank, or made only of `*` characters.

Example: if Alice clicks twice, Bob clicks once, and one masked user clicks once, the `Clicked` row is `4 event rows`, `2 distinct identifiable users`, and `1 masked or missing ID row`. The code does **not** claim that the masked row represents a new unique person.

The workbook does not currently calculate rates. A percentage requires an approved numerator and denominator. “Unique clickers / delivered users” and “click events / targeted users” are different metrics.

## Safety rules

- Never commit or paste a real JWT. The local CLI uses a hidden prompt; Lambda expects Secrets Manager JSON shaped like `{"jwt":"..."}`.
- Never print the authorization header, raw API body, or employee-level rows.
- Treat generated workbooks as security-training data. Keep the S3 bucket private, block public access, restrict readers, and define retention.
- Do not disable TLS verification to fix a certificate problem. Work with the network/security team on the approved corporate CA configuration.
- Do not follow arbitrary pagination URLs returned by the server. This client increments a validated page number against the fixed tenant host.
- Stop on incomplete data. The report is written only after the iterator finishes successfully.
- Use least-privilege IAM. The Lambda role should reach one secret, one report prefix, and the required KMS keys—not every secret and bucket in the account.

## Documentation map

- [Terraform deployment from Mac Terminal](terraform/README.md)
- [Terraform line-by-line walkthrough](docs/terraform-line-by-line.md)
- [Python line-by-line walkthrough, including tests](docs/python-line-by-line.md)

- [Dashboard architecture and meeting questions](docs/dashboard-meeting-brief.md)
- [Paste-ready Lucidchart architecture prompt](docs/lucidchart-prompt.md)

- [Mastery guide](docs/mastery-guide.md): Python, HTTP, API, pagination, metrics, tests, privacy, and a complete execution trace.
- [AWS operations guide](docs/aws-operations.md): packaging, configuration, IAM, Lambda, S3/KMS, scheduling, monitoring, and production gaps.
- [Exercises and extensions](docs/exercises-and-extensions.md): progressive practice, change recipes, test-first extension plans, and mastery checks.
- [Troubleshooting and glossary](docs/troubleshooting-and-glossary.md): symptom-based diagnosis and plain-language definitions.

## A sensible production path

1. Prove access with one known campaign and a one-row probe.
2. Generate one local workbook and reconcile every number with the ZenGuide UI.
3. Get written agreement on campaign identity, event categories, masked identities, denominators, cutoffs, retention, and readers.
4. Add retry/backoff tests and implementation using Proofpoint's current rate-limit guidance.
5. Package and manually invoke a development Lambda with least-privilege roles.
6. Add structured operational logs and an alarm/dead-letter destination without logging employee data.
7. Review the Terraform plan and enable the schedule after the manual AWS run is reliable.
8. Store a versioned aggregate summary so Excel and any future dashboard use the same metric definitions.

The goal is not merely “the script ran.” The goal is: **you can explain the request, defend the math, prove the tests, protect the data, and diagnose the job when it fails.**
