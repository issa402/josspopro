# Troubleshooting and Glossary

Diagnose from the outside in: command/input → client validation → network → HTTP → JSON shape → row rules → workbook → AWS publication. Preserve the original failure category, but never expose tokens or employee data.

## Local setup problems

| Symptom | Likely cause | Safe checks |
|---|---|---|
| `python` not found | The virtual environment may be inactive | In Mac Terminal, run `source .venv/bin/activate` from the repo folder. To check your base installation, run `python3 --version`. |
| `.venv/bin/activate` not found | Wrong folder or environment has not been created | Use `pwd` to confirm you are in the repo folder. Create the environment with `python3 -m venv .venv`, then activate it. |
| `ModuleNotFoundError` | Wrong interpreter or dependencies not installed | Check `python -c "import sys; print(sys.executable)"`; install with that interpreter's `-m pip`. |
| Tests found `0` cases | Wrong working directory/discovery command | Run from repository root: `python -m unittest discover -s tests -v`. |
| Ruff/coverage command missing | Runtime requirements installed, not development requirements | Install `requirements-dev.txt`. |

## Proofpoint client problems

| Symptom | Check first |
|---|---|
| Invalid region | Use only the code's allowlisted `US`, `EU`, `AP`, `CA`, or `IN`; confirm the tenant's actual region. |
| JWT validation error | Paste token only; no `Bearer`, quotes, leading/trailing spaces, or line breaks. |
| Connection/timeout error | DNS, outbound firewall, approved proxy/CA, regional host, and vendor availability. Do not disable TLS verification. |
| Redirect status | Confirm the current official endpoint/tenant host. Redirects are intentionally disabled. |
| HTTP `400` | Current filter names, JSON-encoded campaign list, page limits, exact campaign value. |
| HTTP `401` | Missing/expired/malformed JWT, wrong host, or token issuance problem. |
| HTTP `403` | Token lacks Results API permission, tenant policy denies access, or wrong tenant. |
| HTTP `404` | Endpoint/path/tenant contract changed. Check current vendor docs. |
| HTTP `429` | Rate limit. Read `Retry-After` and vendor guidance before implementing tested backoff. Current code stops. |
| HTTP `5xx` | Vendor/transient failure. Current code stops; do not publish partial output. |
| `200` but not JSON | Proxy/login/error page or contract problem. Inspect only through approved secure diagnostics. |
| Unexpected response shape | `data` is not a list or `links` is not a dictionary; stop and compare current contract. |
| `200` with zero rows | Exact name, campaign readiness, tenant, permissions, filters, timing, and whether no-action rows are supported. |
| Empty page with next link | Inconsistent pagination response. Capture sanitized metadata and contact vendor/support. |
| Page limit reached | More than the configured safety bound or pagination that never terminates. Confirm volume/contract before raising it. |

## Report problems

| Symptom | Meaning/check |
|---|---|
| Row missing `attributes` | Response row does not match the expected schema. |
| Different campaign | API returned a row whose exact campaign name differs from the request. |
| Missing campaign GUID | Report cannot establish stable campaign identity. |
| Name matched multiple campaigns | Same selected name produced more than one GUID; choose a unique/stable selection method. |
| `Unknown` event type | Source field was missing, non-string, or blank. Investigate; it was intentionally not discarded. |
| More event rows than users | Often normal: one identifiable person generated repeated events. |
| Many masked/missing rows | Identity masking/privacy settings or missing source values. Do not treat them as one person. |
| Workbook not created after failure | Expected all-or-nothing behavior. Fix the pull; do not publish partial data. |
| Counts differ from UI | Compare campaign GUID, event definitions, target/delivered population, filters, cutoff, timezone, late results, masked identities, and duplicate rules. |

## AWS problems

| Symptom | Check first |
|---|---|
| Missing Lambda configuration | All four required environment variables exist and contain nonblank values. |
| Secret not found/access denied | Secret ID/ARN, region, execution-role `GetSecretValue`, resource policy, SCP/boundary. |
| Secret decryption failure | Secret KMS key policy plus execution-role `kms:Decrypt` when using a customer-managed key. |
| “valid JWT” secret error | `SecretString` is JSON with a nonblank string `jwt`; no binary secret or different property name. |
| Proofpoint timeout only in Lambda | VPC egress/NAT, DNS, firewall, proxy/CA, Lambda timeout. |
| Cannot write `/tmp` | Destination/path or ephemeral-storage issue; only `/tmp` is writable in the standard Lambda filesystem. |
| S3 `AccessDenied` | `s3:PutObject` on the exact `bucket/prefix/*`, bucket policy, endpoint policy, SCP/boundary. |
| KMS `AccessDenied` on upload | Execution role and report-key policy allow required operations; correct region/key; bucket encryption policy agrees. |
| Scheduler never invokes | Schedule state/timezone/expression, scheduler role/trust policy, target ARN, DLQ, Scheduler metrics/history. |
| Duplicate reports | Asynchronous retries/new request IDs. Define idempotent keys/conditional publication or versioning. |
| Lambda succeeds but report is wrong | Technical success is not business reconciliation. Compare the workbook to the approved source view. |

## Glossary

**Aggregate:** A summary such as a count, rather than the underlying employee event rows.

**API:** A documented interface that lets one program request behavior/data from another.

**Argument:** A value passed to a function or command, such as `--region US`.

**AWS SDK / boto3:** Python library for calling AWS services.

**Bearer token:** Credential sent in an HTTP `Authorization` header; whoever possesses it may use its permissions.

**Boundary validation:** Checking external input before internal code trusts it.

**Campaign GUID:** Stable identifier expected on event rows; stronger identity than a display name.

**CLI:** Command-line interface; here, `main.py` plus terminal arguments.

**Context manager:** A `with` block that guarantees resource cleanup/finalization.

**Data grain:** What one row represents. The input grain here is one API event.

**Data class:** Python class with generated value-object behavior. Frozen data classes resist accidental mutation.

**Dependency:** External package or component the project needs (`requests`, `XlsxWriter`, `boto3`).

**Dictionary / mapping:** Key/value structure such as `{"data": [], "links": {}}`.

**Encryption at rest:** Protecting stored bytes, here via S3 server-side KMS encryption.

**Entry point:** Where execution begins, such as `main.run()` or `lambda_handler()`.

**Environment variable:** Configuration supplied outside source code. Suitable for non-secret settings here; JWT stays in Secrets Manager.

**Event row:** One record returned by the Proofpoint API. One person can create several.

**Exception:** Python signal that an operation cannot continue normally.

**Generator:** Function using `yield` to produce items over time rather than returning one complete list.

**HTTP:** Protocol used for the API request. It includes method, URL, headers, status, and body.

**HTTP header:** Metadata sent with a request/response, such as `Authorization` or `Accept`.

**HTTP status:** Numeric outcome category (`200`, `401`, `429`, and so on).

**IAM:** AWS identity and access management: who/what may perform which action on which resource.

**Idempotency:** Designing repeats/retries so they do not create unintended duplicate effects.

**Integration test:** Test that exercises multiple real components together; the report test writes a real temporary XLSX.

**JSON:** Text data format that becomes Python dictionaries/lists after parsing.

**JWT:** JSON Web Token used here as the Proofpoint API credential. Treat it as a secret.

**KMS:** AWS Key Management Service, which controls cryptographic keys and authorization to use them.

**Lambda:** AWS compute service that invokes `lambda_handler` for an event.

**Least privilege:** Grant only the required actions on the required resources for the required duration.

**Mock:** Controllable fake used by tests instead of a network/AWS dependency.

**Module:** One Python source file that can be imported.

**Pagination:** Dividing a result set into pages and requesting them in sequence.

**PII:** Personally identifiable information; employee identifiers and behavioral results require protection.

**Query parameter:** URL input encoded after `?`, used here for filters and page controls.

**Rate limit:** Server restriction on request frequency/volume, often signaled by HTTP `429`.

**Reconciliation:** Comparing calculated output with an approved source/view under the same filters and cutoff.

**S3 object key:** Name/path-like identifier of an object inside an S3 bucket.

**Secrets Manager:** AWS service used to retrieve the JWT at runtime without embedding it in code.

**SSE-KMS:** S3 server-side encryption using an AWS KMS key.

**Timeout:** Bound on waiting for network connection/data; not necessarily an end-to-end wall-clock limit.

**Unit test:** Test of a small behavior in isolation, usually replacing external systems with mocks.

**Virtual environment:** Isolated Python interpreter/package directory for one project.
