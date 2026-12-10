# Mastery Guide: From Python Beginner to Proofpoint Report Owner

This guide explains the current code as a system. Keep the repository open and follow each name into the real file. The habit to build is: start at an entry point, follow function calls, identify inputs and outputs, and verify assumptions at every external boundary.

## 1. The mental model

The program has four jobs:

1. **Interface:** obtain a campaign name, tenant region, and credential from a person or AWS.
2. **Transport:** turn those values into HTTP and receive JSON pages.
3. **Transformation:** validate event rows and convert them into approved aggregates.
4. **Publication:** write an Excel file locally or upload it to private S3.

```text
input -> validate -> request -> validate response -> paginate -> validate rows
      -> aggregate -> write workbook -> publish location
```

Each arrow can fail. Reliable code gives failures a clear boundary instead of silently producing a partial or misleading report.

## 2. Python concepts used here

### Modules and imports

Every `.py` file is a module. `from proofpoint_client import ProofpointClient` executes that module and makes the class available under the imported name. The guard:

```python
if __name__ == "__main__":
    raise SystemExit(run())
```

means “run the CLI only when this file is launched directly.” Importing `main` in a test defines its functions without prompting for a token.

### Functions, arguments, and return values

`write_report(client, campaign, destination)` receives three objects and returns the final `Path`. Functions make the flow testable: a fake client can stand in for the real one, while the reporting code stays unchanged.

### Classes and instances

`ProofpointClient` is a class: a reusable definition. `ProofpointClient("US", jwt)` creates an instance holding one region and one credential. Methods such as `fetch_page()` receive that instance as `self`.

### Frozen data classes

`@dataclass(frozen=True, slots=True)` generates constructor/comparison behavior, prevents ordinary reassignment after creation, and limits instance attributes to declared slots. `field(repr=False)` keeps the JWT out of the automatically generated representation. It is an anti-accidental-leak measure, not encryption.

`EventMetric` and `CampaignSummary` are immutable result objects. A function returns a new summary instead of giving callers a mutable bag of state.

### Collections

- A `dict` maps keys to values: the API payload uses keys such as `data` and `links`.
- A `list` holds ordered rows: one response page's `data` is expected to be a list.
- A `tuple` is an ordered immutable sequence: report metrics are stored as a tuple.
- A `frozenset` stores unique immutable values: it deduplicates identifiers and campaign GUIDs.
- A `Mapping` is the general “key/value object” interface accepted by validation code.

### Type hints

`campaign: str` and `-> CampaignSummary` document expected types for readers and tools. Python does not automatically enforce every annotation at runtime, which is why the code still uses `isinstance()` at external boundaries.

### Exceptions

- `ValueError` means supplied or returned data violates a required shape or rule.
- `RuntimeError` means the operation could not complete, such as an HTTP failure or incomplete pagination.
- `requests.RequestException` is caught and replaced with a generic message so low-level details are not exposed.

An exception stops the current path unless a caller catches it. In `write_report()`, event iteration completes before the output path and workbook are created. Therefore a page-two exception prevents a new workbook.

### Generators and `yield from`

`iter_events()` is a generator. It asks for one page, yields each row, then asks for the next page. It does not first build one giant list:

```text
call next() -> fetch page 1 -> yield row 1 -> yield row 2
call next() -> fetch page 2 -> yield row 3 -> stop when links.next is empty
```

`yield from rows` emits each member of `rows`. The report consumes this stream with `reduce()`, which passes a new aggregation state from one event to the next.

### Context managers

`with` guarantees cleanup:

- `with xlsxwriter.Workbook(...)` finalizes and closes the ZIP-based XLSX file.
- `with TemporaryDirectory(...)` removes Lambda's temporary folder after the block.
- `with path.open("rb")` closes the file after S3 consumes it.

## 3. What an API request contains

An API is a documented interface between programs. Proofpoint operates the server. This Python repository is the client. `requests` translates Python values into HTTP.

Every call should be explainable with five questions:

| Question | Answer in this client |
|---|---|
| Method? | `GET`, because the program reads results. |
| URL? | `https://<regional-host>/api/reporting/phishing`. |
| Authentication? | `Authorization: Bearer <JWT>`. |
| Inputs? | Campaign filter, include-no-action flag, page number, and page size in the query string. |
| Output? | An HTTP status and JSON object containing `data` and `links`. |

See the official [Requests quickstart](https://requests.readthedocs.io/en/stable/user/quickstart/) for parameters, headers, JSON, and errors.

### URL and tenant region

`HOSTS` maps an allowed region code to a fixed host. This is an allowlist: arbitrary user-supplied hosts cannot receive the bearer credential. The region selects the Proofpoint tenant endpoint; it is not necessarily the AWS region where Lambda runs.

### JWT and bearer authentication

A JWT is a credential string. “Bearer” means possession of the token authorizes the request according to the server's permissions. The header is constructed in memory:

```text
Authorization: Bearer eyJ...
```

The user supplies the token alone. Input containing whitespace—including `Bearer token`—is rejected. Never decode and trust JWT claims locally as a substitute for the server's authorization decision.

### Query parameters and JSON encoding

The campaign filter is a JSON-encoded list inside a query parameter:

```python
"filter[_campaignname]": json.dumps([normalized_campaign])
```

That is different from JSON in a request body. `requests` URL-encodes the parameter dictionary. Characters such as spaces and `&` become safe query-string representations.

### Timeout tuple

`timeout=(5, 30)` gives a connection timeout and a read timeout. Requests explains that these are not a guaranteed wall-clock limit; the read timeout concerns waiting for server bytes. Most external calls should set timeouts because Requests otherwise waits indefinitely. See [Requests advanced timeout documentation](https://requests.readthedocs.io/en/stable/user/advanced/#timeouts).

### Redirects are disabled

`allow_redirects=False` prevents an automatic follow to another URL. The fixed host and disabled redirects reduce the risk of forwarding the bearer header somewhere unexpected. A redirect therefore appears as a non-200 failure that must be investigated.

## 4. Response validation

The client accepts only HTTP `200`. Other statuses become a message containing only status and page number. That is intentionally less detailed than logging a body that may include sensitive or vendor-specific data.

Next, `response.json()` parses JSON text into Python objects. HTTP success does not guarantee valid JSON. Finally, the program checks only the contract it needs:

```text
payload is a dictionary
payload["data"] is a list
payload["links"] is a dictionary
```

This is boundary validation. Internal code can then rely on those facts, while row-level validation happens in `report.py`.

## 5. Pagination, step by step

One response cannot always contain every event. Pagination divides results into pages.

1. `iter_events()` starts at page number 1.
2. `fetch_page()` asks for up to 100 rows.
3. The generator yields that page's rows.
4. If `links.next` is truthy, it requests the next integer page against the same fixed URL.
5. If `links.next` is absent/falsy, it returns normally.
6. If a next link exists but the page contains no rows, it fails instead of looping through suspicious empty pages.
7. If the default 100-page bound is exhausted while a next link remains, it fails rather than silently claiming completeness.

The client does not navigate to the returned link. It treats that value only as “there is another page.” This preserves the allowlisted host and known filter parameters.

Open question for a real tenant: confirm the current maximum page size, pagination semantics, rate limits, and late-result behavior in Proofpoint's current documentation or with Support.

## 6. Report validation and metric math

### Campaign identity

Every row must contain the exact requested `campaignname` and a nonblank `campaign_guid`. The code collects GUIDs in a `frozenset`. More than one GUID for the same requested name causes a failure. A human-friendly name is useful for selection; a GUID is the stronger stored identity.

### Event types

Each row increments one event-type count. A missing, non-string, or blank event type becomes `Unknown` so data loss stays visible.

### Identifiable users

Email-like identifier strings are trimmed and `casefold()`ed. `Alice@Example.test` and `alice@example.test` therefore count as the same identifiable user within one event type.

A blank value, missing field, or all-asterisks value is not placed in the unique-user set. It increments `unidentified_rows` instead. Ten masked rows may represent one person or ten people; the code refuses to invent an answer.

### Grain and formulas

“Grain” means what one row represents. Here, the input grain is one API event row. The output grain is one event type within one campaign summary.

Suppose a campaign returns:

```text
Alice clicked twice
Bob clicked once
one masked identifier clicked once
```

Then:

```text
Clicked event rows                  = 4
Clicked distinct identifiable users = 2
Clicked masked/missing ID rows       = 1
```

Do not add distinct counts across event types to estimate total failed users. A person who clicked and submitted appears in both sets. A combined metric needs the union of approved person identifiers, plus an explicit policy for masked rows.

### Why there are no rates yet

A rate needs:

- a named numerator;
- a named denominator;
- qualifying event categories;
- a population rule;
- a reporting cutoff;
- a masked-identity rule;
- a metric-definition version.

The current endpoint fields and starter code do not establish all of those business decisions. Store numerator and denominator with any future percentage; use “unavailable” rather than zero when the denominator is missing or zero.

## 7. Workbook creation

XLSX files are ZIP containers of XML documents. `XlsxWriter` creates one worksheet named `Campaign Summary`, sets readable column widths, formats headers, writes campaign name/GUID, writes numeric aggregates, and freezes the table header. See the official [XlsxWriter documentation](https://xlsxwriter.readthedocs.io/).

Raw API events and employee identifiers are not written. The destination directory is created only after all rows have been pulled and summarized. Generated `.xlsx` files and `output/` are ignored by Git.

## 8. Local execution trace

For:

```bash
python main.py report --region US --campaign "Campaign A"
```

trace the calls:

```text
Python executes main.py
  -> run() parses command, region, campaign, output
  -> getpass() reads JWT without echoing it
  -> ProofpointClient validates region and JWT
  -> write_report(client, campaign, path)
       -> client.iter_events(campaign)
            -> fetch_page(page 1), then page 2 ...
       -> summarize_events validates and aggregates the complete stream
       -> XlsxWriter creates output/campaign-report.xlsx
  -> main prints only the saved path
```

`probe` stops after `fetch_page(..., page_size=1)`. It proves basic connectivity/authentication and response shape, not full pagination or metric correctness.

## 9. How the tests prove behavior

Tests are executable claims. Run them with:

```bash
python -m unittest discover -s tests -v
```

### Mocking network calls

`@patch("proofpoint_client.requests.get")` temporarily replaces the exact imported name used by the client. The mock:

- returns controlled statuses and payloads;
- records URL, headers, parameters, timeout, and redirect settings;
- raises controlled exceptions;
- never contacts Proofpoint.

`side_effect` provides page-one and page-two responses in order. Tests then inspect `call_args_list` to prove page numbers were `1, 2`.

### Report tests

`FakeClient` implements the one method `write_report()` needs: `iter_events()`. Synthetic rows verify case-insensitive deduplication, masked counts, malformed rows, cross-campaign rows, missing/multiple GUIDs, real XLSX creation, and the absence of output after a page failure.

### Lambda tests

The Lambda tests replace `boto3.client`, secret retrieval, client construction, and report generation. They assert bucket, key, MIME type, `aws:kms`, and KMS key ID without using an AWS account.

### What offline tests cannot prove

- a real JWT is valid and authorized;
- the host and filter fields match the current tenant API;
- a corporate proxy or CA allows the connection;
- the event fields mean what stakeholders assume;
- counts reconcile with the ZenGuide UI;
- the Lambda package imports in the selected AWS runtime;
- IAM, KMS key policy, bucket policy, network, timeout, memory, or schedule are correct.

The test pyramid for this project is: offline unit/integration tests → one-row live probe → full report reconciliation → manual development Lambda invocation → scheduled production run.

## 10. Security and privacy boundaries

### Secrets

`.gitignore` excludes `.env` and `.env.*`, but an ignore rule is not a vault. Local tokens live only in process memory after the hidden prompt. AWS uses Secrets Manager. If a real token is ever committed, printed in CI, pasted into a ticket, or exposed in chat, revoke/rotate it and review access logs.

### Personal data

Phishing results can reveal employee identity and behavior. Apply your organization's data classification, access, retention, monitoring, and incident-response rules. The workbook is aggregate-only, but small groups and campaign names may still be sensitive.

### Network

The client uses HTTPS, an allowlisted region host, no automatic redirects, and bounded waits. Corporate inspection/proxy requirements must be implemented through approved certificate and network configuration—not `verify=False`.

### Failure behavior

The code fails closed on unknown region, malformed token, invalid pages, unexpected response shape, cross-campaign rows, missing/ambiguous GUIDs, incomplete pagination, missing Lambda configuration, malformed secret JSON, and upload failures.

## 11. How to read unfamiliar code yourself

Use this repeatable method:

1. Find entry points (`if __name__`, `lambda_handler`).
2. List external inputs (arguments, prompt, event, environment, secret, HTTP JSON).
3. Follow each called function into its defining module.
4. At every boundary, write down validation, output, and possible exception.
5. Find external side effects (network, file, AWS upload).
6. Read tests as examples of intended behavior.
7. Change one synthetic value and predict which test result changes.
8. Only then design an extension.

If you can draw the call path, identify trusted and untrusted values, explain the metric grain, and name the test for each failure, you understand the project rather than merely knowing how to run it.
