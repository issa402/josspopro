# Rehearse the ZenGuide API pilot from start to finish

In this rehearsal you will read one endpoint from the vendor documentation, predict a response, walk through its Python types, and turn fake API data into an Excel report. Then you can explain exactly what changes when the same code runs in AWS.

## 1. Read an endpoint like an engineer

Open the [ZenGuide API reference](https://proofpoint.securityeducation.com/api/reporting/documentation/) and find the Phishing operation. Read the method, regional server, path, permission, query parameters, and HTTP 200 response, in that order. The downloadable [OpenAPI schema](https://proofpoint.securityeducation.com/api/reporting/openapi.yaml) describes the same contract in YAML.

| Find in the docs | What to write down for this pilot | Find it in the repo |
| --- | --- | --- |
| `servers`, `paths`, and `get` | Use the tenant's regional base URL and append `/phishing`. The full US example is `https://results.us.securityeducation.com/api/reporting/phishing`. | `HOSTS` and `ProofpointClient.url` |
| `security` and `securitySchemes` | The request uses `Authorization: Bearer <raw JWT>`. Confirm your credential and scope with the tenant admin. | `headers` in `fetch_page()` |
| `parameters` | The campaign filter takes a JSON array in one query parameter. Page number and size are separate. | `params` and `json.dumps([normalized_campaign])` |
| `responses` → `200` → `application/json` | `data` contains event records and `links` carries pagination information. | `response.json()` and the envelope checks |
| `schema`, `properties`, `items`, and `$ref` | `properties` names object keys, `items` describes each array entry, and `$ref` points to another definition. | `fetch_page()` validates the page. `report.py` checks the fields it uses. |
| `type`, `required`, `nullable` | Ask three separate questions. What type is the value? Must the key exist? Can a present key contain null? | `isinstance()`, bracket lookups, and `.get()` |

Remember the difference between a **schema**, an **example**, and a **business rule**. The schema describes a shape. An example shows one response. The report defines what is safe to count. Proofpoint's schema allows a null campaign GUID, for example. Our report requires a nonempty GUID because it must ensure every row belongs to the same campaign.

## 2. Turn the JSON shape into Python lookups

Read the real [synthetic fixture](../examples/phishing-page.json) beside the [API schema lab](api-schema-lab.md). Start with a single question: “What is the event label in the first record?”

```python
rows = payload["data"]  # list of event records
row = rows[0]  # first record, a dict
attributes = row["attributes"]  # nested dict for this record
label = attributes["eventtype"]  # "Email Click"
bounced = attributes.get("bounced")  # False for this record
```

The contract gives you the exact key names. Try pointing at each level in the JSON file before you write the lookup. `data` is the whole collection. `[0]` selects one record. `"attributes"` is inside that record. The event label is one value inside the attributes.

Predict these mistakes before running the lab. `payload["attributes"]` raises `KeyError` because the key is one level deeper. `payload["data"]["attributes"]` raises `TypeError` because a list needs an index. `payload["data"][0]` raises `IndexError` when the list is empty. Missing and JSON null can both become `None` via `.get()`. Use `"bounced" in attributes` when you need to distinguish them.

## 3. Follow the same Bearer header from two starting points

| Step | Mac Terminal | AWS Lambda |
| --- | --- | --- |
| Start | You run `main.py probe` or `main.py report`. | A manual invocation or the configured schedule sends `{"campaign_name":"Practice Campaign"}`. |
| Find the credential | The approved token reaches you via the company secret-sharing process. `getpass()` receives the raw JWT at the hidden prompt. | Terraform gives Lambda `PROOFPOINT_SECRET_ID`, a reference. The Lambda AWS role allows `GetSecretValue`. The secret value is JSON with a `jwt` key. |
| Use the credential | `main.py` passes the raw JWT to `ProofpointClient`. | `aws_handler.py` extracts the raw JWT and passes it to the same client. |
| Send the request | The client sends `Authorization: Bearer <raw JWT>` over HTTPS to Proofpoint. | Exactly the same header goes to Proofpoint. AWS calls use the Lambda role. |
| Handle the result | Probe prints a row count. Report writes an Excel workbook to your chosen local path. | The handler builds the workbook under `/tmp`, uploads it to private KMS-encrypted S3, and returns the object location. |

A **JWT** is the credential string. **Bearer** is the HTTP authorization scheme used to present that credential. For example, the placeholder raw value `demo-token` would become the header value `Bearer demo-token`. The prefix is added by the shared client. For the real pilot, ask the authorized ZenGuide admin to issue or provide an approved Results API JWT, confirm its scope and exact expiry, and arrange rotation through your company's process. The public schema does not specify a single lifetime. The documented delay after token creation is separate from expiry. [Proofpoint credential contract](https://proofpoint.securityeducation.com/api/reporting/openapi.yaml)

## 4. Run the whole flow without an account

From the repo folder on your Mac, after [setup](../README.md#install-on-macos), paste this block. It intercepts the HTTP request and credential prompt, then runs the real CLI, client, and workbook writer using the fixture. It makes no live call.

```zsh
source .venv/bin/activate
python - <<'PY'
import json
from pathlib import Path
from unittest.mock import Mock, patch

import main

fixture = json.loads(Path("examples/phishing-page.json").read_text(encoding="utf-8"))
response = Mock(status_code=200)
response.json.return_value = fixture
output = "output/api-rehearsal.xlsx"

with patch("main.getpass", return_value="demo-token"), patch(
    "proofpoint_client.requests.get", return_value=response
) as get:
    main.run(["report", "--region", "US", "--campaign", "Practice Campaign",
              "--output", output])
    request = get.call_args
    print("Endpoint:", request.args[0])
    print("Campaign query value:", request.kwargs["params"]["filter[_campaignname]"])
    print("Dummy Authorization header:", request.kwargs["headers"]["Authorization"])
PY
open output/api-rehearsal.xlsx
```

The dummy header should read `Bearer demo-token`. The workbook should show `Email Click` with **3 rows, 1 distinct identifiable user, and 1 masked or missing-ID row**, and `No Action` with **1 row, 1 distinct identifiable user, and 0 masked or missing-ID rows**. The two visible click rows belong to the same person with differently capitalized identifiers. They are two events that count as one known user.

For a multi-page rehearsal, continue with [the two-page and failure exercises](mac-learning-lab.md#3-generate-a-workbook-offline). In a live call, do not print the Authorization header or employee rows. This block can print the header because the credential is a hard-coded dummy and the client is mocked.

## 5. Walk into the meeting with a concrete pilot

1. **Show the request and the workbook from the offline rehearsal.** Explain the endpoint, the campaign filter, one JSON lookup, and the difference between click rows and people.
2. **Ask for three decisions.** Which completed campaign and official report should we reconcile against? Does “post-pathway” select the campaign or also require training data? Who can issue the approved reporting JWT and confirm the tenant region, scope, expiry, and rotation?
3. **Run the approved live probe when you have the answers.** From Mac Terminal, use `python main.py probe --region US --campaign "Exact approved campaign name"` with your actual tenant region. Use the hidden prompt. If the call works, use the `report` command and compare the matching campaign GUID, population, and report cutoff against ZenGuide.
4. **Talk through what happens next.** Verify one manual AWS invocation, including private S3 output and the intended KMS key. Enable scheduling after approval. Build an aggregate dataset and dashboard after the report definitions are agreed. Leave the click rate unavailable until the official denominator and masked-identity treatment are confirmed. [Mac Terraform runbook](../terraform/README.md) · [Dashboard meeting brief](dashboard-meeting-brief.md)

Here is a 30-second explanation you can use:

> “We start with one approved completed simulation. Python sends a paginated read request to the ZenGuide Results API using a reporting JWT. Each record has an attributes object, and we use its campaign GUID and event type to validate and count the results. First, we reconcile the Excel workbook with ZenGuide. Then we can run the same Python in Lambda using Secrets Manager and private S3. The dashboard comes after we agree which numbers and denominators it should publish.”

## Check your understanding before tomorrow

1. The docs show `data: []`. Did the request necessarily fail? What check must come before `data[0]`?
2. The first page says there is another page, but page two returns HTTP 429. What does the current code publish?
3. Someone asks you to add a training completion field. Where do you find its exact key and type? What else do you need before combining training and simulation data?
4. The pilot shows 20 click rows and 12 identifiable clickers. Which figure is a count of people? What else do you need to report a click rate?

<details>
<summary>Check your answers</summary>

1. HTTP 200 can return an empty list. Check that `data` contains at least one row before selecting the first.
2. The current client raises an error and the report creates no new workbook. An incomplete pull cannot produce a complete report.
3. Read the training operation's response schema and follow its references to the field definition. Confirm the intended join key, who is included, and how records map to the pathway with the reporting owner before joining anything.
4. Twelve is the identifiable-person count. You need the approved population denominator, a matching reporting window and scope, and an agreed rule for masked users.

</details>
