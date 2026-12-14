# Learn to read the Proofpoint API schema

Try this on your Mac with the [synthetic phishing page](../examples/phishing-page.json). The example shows the response shape our client reads and uses fake values. It includes extra fields to practice reading the schema. You need no token for the lab.

## 1. Separate the request from the response

```text
GET https://results.us.securityeducation.com/api/reporting/phishing
Authorization: Bearer <raw-jwt>
Accept: application/json

Query parameters, shown before URL encoding:
  filter[_campaignname]     ["Practice Campaign"]
  filter[_includenoaction]   TRUE
  page[number]              1
  page[size]                1
```

`GET` asks for data. The host selects the US tenant region in this example. The path selects the phishing simulation dataset. Headers carry credentials and the desired response format. Query parameters tell Proofpoint which records and page to return. In the request, `["Practice Campaign"]` is JSON **text inside one query parameter**. In Python the client uses `json.dumps([campaign])` to produce that text, and Requests URL-encodes it. [Client source](../proofpoint_client.py) · [Proofpoint OpenAPI schema](https://proofpoint.securityeducation.com/api/reporting/openapi.yaml)

## 2. Find out why the code says `["attributes"]`

An **API schema** is a contract describing the response shape, keys, types, and which values may be absent or null. To read it, find `paths` → `/phishing` → `get` → response `200` → `application/json`. Compare the response example with the schema and follow any `$ref` to the field definitions under `components`. Repeat this for each endpoint because fields can differ. [Interactive API reference](https://proofpoint.securityeducation.com/api/reporting/documentation/) · [OpenAPI YAML](https://proofpoint.securityeducation.com/api/reporting/openapi.yaml)

```text
payload                      dict: the decoded page
├─ "data"                    list: event records in this page
│  └─ [0]                    dict: the first record (indexes start at zero)
│     ├─ "type", "id"        record-level fields
│     └─ "attributes"        dict: field values for this record
│        ├─ "campaign_guid"  string: campaign identity
│        ├─ "eventtype"      string: event label
│        └─ "bounced"        Boolean, null, or absent in the practice data
└─ "links"                   dict: pagination information
   └─ "next"                 next-page marker, or null in this example
```

`payload["data"][0]["attributes"]["eventtype"]` walks one level at a time. A **string inside brackets** looks up a dictionary key. A **number inside brackets** indexes a list. `{"attributes": {...}}` defines an object, while `["attributes"]` by itself creates a one-item list. After a dictionary variable, as in `row["attributes"]`, those same brackets perform a lookup. Here the exact key is plural, with matching quotes and a closing square bracket.

| Value | JSON → Python | What to watch for |
| --- | --- | --- |
| `data` | array → `list` | Empty lists have no index zero. Check for rows before using `[0]`. |
| `attributes`, `links` | object → `dict` | A required key accessed with brackets can raise `KeyError`. Validate the value's shape. |
| `campaign_guid`, `eventtype` | string → `str` | Preserve exact field names and treat an ID as text. The repo requires one nonempty campaign GUID for a report even though the vendor schema allows null. |
| `bounced` | `true` / `false` → `True` / `False` | The text `"false"` has a different type. The current report does not calculate a bounce metric. |
| `bounced: null` | `null` → `None` | A missing key is different from a present key with a null value. Check membership to tell them apart. |
| `useremailaddress` | string → `str` | A masked value such as `******` cannot identify a unique person. Keep real identifiers out of console output and shared fixtures. |

## 3. Work through it in Mac Terminal

From the repo folder, after [macOS setup](../README.md#install-on-macos), paste the whole block:

```zsh
source .venv/bin/activate
python - <<'PY'
import json
from pathlib import Path

from report import summarize_events

payload = json.loads(Path("examples/phishing-page.json").read_text(encoding="utf-8"))
rows = payload["data"]

if rows:
    first_attributes = rows[0]["attributes"]
    print("First event:", first_attributes["eventtype"])

for row in rows:
    attributes = row["attributes"]
    if "bounced" in attributes:
        print("Bounce value:", attributes["bounced"])
    else:
        print("Bounce field: missing")

print("More pages:", bool(payload["links"].get("next")))
summary = summarize_events(rows, "Practice Campaign")
for metric in summary.metrics:
    print(metric.event_type, metric.event_rows,
          metric.distinct_users, metric.unidentified_rows)
PY
```

Expected output:

```text
First event: Email Click
Bounce value: False
Bounce value: None
Bounce field: missing
Bounce value: True
More pages: False
Email Click 3 1 1
No Action 1 1 0
```

The last three numbers on each line are event rows, distinct identifiable users, and rows with masked or missing identity. Two click rows use different capitalization for the same address. The third click row is masked. The size of this response and the number of users who clicked are different measures. A false bounce flag alone does not establish a delivered-recipient denominator.

Try changing `payload["data"]` to `payload["attributes"]` and predict the error. Then restore it and replace the membership test with `attributes.get("bounced")`. Notice how a missing value and a present null both become `None`. On a live response, the client validates the page envelope and [report.py](../report.py) validates the rows it uses.

**When adding a field to the report**, first find its exact key in the vendor schema, then map its type, missing/null behavior, and meaning. Add synthetic test rows for each case. Only then change [report.py](../report.py) and compare the results to the matching official campaign report. The fixture supports learning and does not change the report's fields.

## 4. Get an approved credential and make one call

Ask the ZenGuide Super Admin or whichever admin your organization authorizes to issue tokens for an approved **ZenGuide Results API JWT**, delivered through the company's secret-sharing process. Ask for the tenant region, the exact expiry in UTC, the approved endpoint or scope, and one approved campaign name. Proofpoint lists `SuperAdmin`, `ReportingAdmin`, and `ReportingApi` as accepted permissions for the phishing endpoint. A reporting role in the UI and permission to issue an API credential are separate questions for your admin. [Proofpoint OpenAPI schema](https://proofpoint.securityeducation.com/api/reporting/openapi.yaml)

```zsh
python main.py probe --region US --campaign "Exact approved campaign name"
```

Use your ZenGuide tenant's region in place of `US` if needed. Paste the raw token only at the hidden prompt. The client adds the `Bearer ` prefix and prints aggregate probe information. You don't need AWS or a server for this local call. If you need to retain the token between sessions, use the company-approved secret vault.

For this repo's deployed Lambda, store the raw token in **AWS Secrets Manager** as JSON shaped like `{"jwt":"<raw-jwt>"}`. Terraform sets `PROOFPOINT_SECRET_ID` to the secret's reference. The handler reads the secret at runtime. Use the equivalent company-approved runtime vault if the job is deployed elsewhere. Keep the token out of Git, chat, logs, shell arguments, and Terraform inputs or state. [Repo AWS setup](aws-operations.md) · [AWS Secrets Manager Python SDK guide](https://docs.aws.amazon.com/secretsmanager/latest/userguide/retrieving-secrets-python-sdk.html)

**Expiry** depends on the issued token and tenant policy. The public ZenGuide schema doesn't give a universal lifetime. Use the expiry shown at issuance and ask who owns rotation. If present, the JWT's `exp` claim names an expiry in Unix seconds. Reading a claim does not validate the token or prove it hasn't been revoked. Keep real JWTs out of online decoders. Proofpoint also documents that data can take up to 24 hours to become available after token creation. That's an availability window. [Proofpoint OpenAPI schema](https://proofpoint.securityeducation.com/api/reporting/openapi.yaml) · [JWT standard, exp claim](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4)

If the probe succeeds, run [the pilot report](../README.md#lab-3-generate-the-workbook) and reconcile it against the approved ZenGuide report. For an empty page, check the exact campaign, filters, and data availability. For HTTP 401, check the credential and expiry. For 403, confirm permission and tenant scope with the issuer. For 429, stop and follow Proofpoint's rate-limit guidance.
