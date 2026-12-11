# Exercises and Extensions

These exercises build skill in layers. Use synthetic data until an exercise explicitly reaches a tenant. For code changes, follow red → green → refactor: write a failing test, run it, implement the smallest change, rerun the same test, then run the full suite and coverage.

## Level 1: Python and HTTP foundations

### Exercise 1: predict URL encoding

In `api_lab.py`, temporarily change the synthetic campaign to `Training & Security`.

1. Predict the prepared URL.
2. Run without `--send`.
3. Explain why the ampersand does not create a second parameter.
4. Restore the original value.

Mastery check: explain the difference between the Python `PARAMS` dictionary and the encoded query string.

### Exercise 2: read nested JSON

Create a scratch file (do not commit real data):

```python
payload = {
    "data": [
        {"attributes": {"eventtype": "Clicked", "useremailaddress": "a@example.test"}},
        {"attributes": {"eventtype": "Clicked", "useremailaddress": "a@example.test"}},
        {"attributes": {"eventtype": "Clicked", "useremailaddress": "b@example.test"}},
    ],
    "links": {"next": None},
}
```

Print the number of rows, number of unique identifiers, and whether another page exists. Predict `3`, `2`, and `False` before running.

### Exercise 3: trace a probe

Without running the code, write the ordered function calls for:

```bash
python main.py probe --region US --campaign "Practice Campaign"
```

Then compare with `main.py` and `proofpoint_client.py`. Identify exactly where the token is read, validated, added to a header, and prevented from appearing in `repr(client)`.

## Level 2: testing and report math

### Exercise 4: add a client test

Write a test proving `page_size=True` is rejected even though Python treats `bool` as a subclass of `int`. Run it first and observe whether it is already green. If it is already green, explain which condition covers it; do not change production code without a failing behavior.

### Exercise 5: prove event-type separation

Add synthetic `Clicked` and `Submitted` rows for the same identifier. Assert that each event type has one distinct user. Then explain why adding those two counts would incorrectly imply two people.

### Exercise 6: inspect a workbook

Use the fake-client pattern from `tests/test_report.py` to create a report under a temporary directory. Open it manually and locate:

- campaign name and GUID;
- header row;
- event row count;
- unique identifiable users;
- masked/missing rows;
- frozen header behavior.

Explain why the test checks the leading `PK` bytes: XLSX is ZIP-based.

## Level 3: live validation

Only use approved access and a known test/pilot campaign.

### Exercise 7: one-row tenant probe

Run `probe`, record only non-sensitive operational facts, and answer:

- Which regional host was used?
- Did authentication succeed?
- Was at least one row returned?
- Did the response say another page exists?
- Which current Proofpoint document confirms the path, filters, limits, and response fields?

Do not paste the JWT or raw event into notes.

### Exercise 8: reconcile one campaign

Generate the workbook and compare each event category with the approved ZenGuide view. Record the UI filter, campaign GUID, population, cutoff, timezone, and any discrepancy. Do not “fix” a discrepancy by changing code until you know whether the source, filter, definition, timing, or code is wrong.

## Level 4: extensions

### Extension A: JSON summary output

Goal: make a machine-readable artifact without duplicating metric logic.

1. Add a failing test for a `summary_to_dict(summary)` pure function.
2. Implement it using `CampaignSummary` and `EventMetric`.
3. Add a writer that serializes only aggregate values.
4. Keep Excel and JSON driven by the same summary object.
5. Document schema/version and privacy classification.

Do not re-fetch or recalculate separately for each output format.

### Extension B: retry with exponential backoff

Goal: retry only failures the vendor says are transient.

Before code, confirm current Proofpoint guidance for `429`, `Retry-After`, and `5xx`. Tests should define:

- retryable statuses;
- maximum attempts;
- delay calculation and upper bound;
- whether `Retry-After` wins;
- no retry for authentication/validation failures;
- deterministic sleep mocking;
- final sanitized error;
- no workbook after exhausted retries.

Consider `requests.Session` with an explicitly configured adapter, but keep bearer headers constrained to the fixed host.

### Extension C: campaign GUID input

Goal: select a campaign by stable identity rather than ambiguous name.

1. Verify the vendor's supported GUID filter.
2. Add CLI and client tests first.
3. Validate the returned GUID on every row.
4. Preserve a display name separately.
5. Decide migration behavior for existing name-based commands.

### Extension D: structured run record

Goal: make operations observable without saving raw events.

Define an immutable run record with:

- run ID, start/end time, status;
- tenant/approved campaign reference;
- pages and rows read;
- output bucket/key;
- sanitized failure category;
- metric version and reporting cutoff.

Write tests proving tokens and identifiers cannot be serialized into it.

### Extension E: production-safe object keys

Goal: make retries deliberate.

Replace request-ID-only keys with a documented identity such as:

```text
proofpoint-reports/<tenant>/<campaign-guid>/<cutoff>/<metric-version>/report.xlsx
```

Decide whether repeated publication should fail conditionally, create an S3 version, or replace a canonical object from an immutable summary. Test concurrent/repeated invocation behavior before deployment.

### Extension F: approved rates

Goal: publish a percentage that stakeholders can defend.

Obtain written definitions for numerator, denominator, event categories, cutoff, population, masked IDs, and zero/missing denominator. Add fields for both raw numerator and denominator. Tests must cover zero, missing, duplicates, overlap between categories, and late events.

### Extension G: automatic campaign selection

Goal: stop hand-supplying a campaign name.

This is a separate product feature, not a small string change. Define:

- how campaigns are listed;
- what “complete” means;
- tenant/timezone and cutoff behavior;
- how already-published campaigns are detected;
- what late events do;
- how two similarly named campaigns are distinguished;
- how an operator overrides a bad automatic decision.

### Extension H: harden the Terraform pilot

Goal: reproducibly create Lambda, bucket, KMS key, secret reference, roles, log group, alarms, dead-letter queue, and schedule.

Start with the [Terraform pilot](../terraform/README.md), then adapt it to your team's approved backend, retention policy, and verification workflow. Test changes with mock plans. Keep secret values outside state and templates. Document rollback and teardown behavior.

## Things not to “improve” casually

- Do not log raw responses for debugging.
- Do not accept an arbitrary base URL from CLI input.
- Do not set `verify=False`.
- Do not follow a server-supplied absolute next URL with the bearer header.
- Do not convert missing denominators to zero.
- Do not treat masked rows as one unique person.
- Do not write the workbook before all pages succeed.
- Do not grant wildcard secret/bucket/KMS permissions to make deployment easier.
- Do not schedule an unreconciled report.

## Final mastery demonstration

You are ready to own the project when you can do all of the following without reading a script:

1. Draw local and AWS data flows.
2. Explain method, URL, header, query parameters, timeout, redirect behavior, and JSON response.
3. Show how page 2 is selected and how the loop stops.
4. Calculate event rows, identifiable users, and masked rows from a synthetic example.
5. Explain why a rate is absent.
6. Point to a test for request construction, pagination, malformed data, partial pull, CLI, and AWS upload.
7. State what mocks prove and what requires a live check.
8. Describe the minimum IAM actions and policy/resource boundaries.
9. Diagnose a `401`, `429`, malformed JSON, mismatched GUID, and S3/KMS denial.
10. Propose one extension as a test-first change with security and operational acceptance criteria.
