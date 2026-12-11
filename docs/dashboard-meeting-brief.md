# ZenGuide dashboard architecture and meeting questions

Use one completed post-pathway simulation as the pilot. Pull its results through the ZenGuide Results API, reconcile the counts against the matching ZenGuide report, and publish a versioned aggregate snapshot. The dashboard can then refresh from that snapshot on its own cadence.

> “We have a Python starter that reads phishing results for one named campaign, validates that the rows belong to the same campaign, and generates Excel counts. For the dashboard, I’m proposing that the same reporting logic publish an aggregate dataset. I’d like us to confirm how we identify a completed post-pathway campaign, which population our rates should use, and when the numbers are ready to publish.”

## APIs and data flow

| Interface | What we use it for | Status |
| --- | --- | --- |
| ZenGuide Results API | Read paginated simulation results. The starter calls `GET /api/reporting/phishing` on the configured regional host with a bearer JWT, a campaign-name filter, a no-action flag, and numbered pages. | Code and mocked tests exist. Verify the tenant contract and pagination with Proofpoint. |
| Campaign metadata or completion signal | Find finished campaigns reliably, associate them with a pathway if needed, and determine when to report. | Exact vendor endpoint, field, or export is open. Start with a manually approved pilot campaign. |
| Training or pathway results | Add training completion or compare pre- and post-pathway outcomes if the reporting owner requests it. | Proofpoint's reply confirms general training access. Exact endpoint, visibility, and join keys need confirmation. |
| AWS Secrets Manager `GetSecretValue` and S3 `PutObject` | Retrieve the reporting JWT in Lambda and write an encrypted Excel workbook. | Handler and Terraform pilot exist. The schedule starts disabled and live AWS execution is pending. [Terraform pilot](../terraform/README.md) |
| Athena and the approved BI connector | Query published S3 aggregates for dashboard refresh. Amazon Athena with Power BI is one possible AWS-based route. | Proposed. Confirm the BI platform, managed connection, credentials, and refresh owner. [Athena](https://docs.aws.amazon.com/athena/latest/ug/what-is.html) · [Power Query Athena connector](https://learn.microsoft.com/en-us/power-query/connectors/amazon-athena) |

Proofpoint’s reply confirms that Results API data can be pulled on a schedule and integrated into a dashboard. The setup page could not be checked from this environment. Ask for the applicable spec and a sanitized sample from the same kind of campaign. [ZenGuide Results API setup](https://community.securityeducation.com/s/article/Reports-API-Results-API-Setup)

```text
Today: main.py or aws_handler.py → ProofpointClient ↔ ZenGuide Results API
                                      ↓
                          report.py → Excel (local or S3)

Proposed: scheduled Lambda → same client + summary
                                      ↓
                   S3 aggregate snapshots → query layer → BI dashboard
```

Use one snapshot per tenant, campaign GUID, reporting cutoff, and metric-definition version. Store event-type counts, visible-user counts, unidentified-row counts, approved numerators and denominators when available, and the last successful refresh time. Keep event-level identifiers in the processing job. Only publish after all pages pass validation. Charts can filter by campaign and time, show distinct clickers alongside event totals, and add rates once the denominator and identity rules are agreed.

For example, five click events from three identifiable users mean five events and three distinct clickers. If the authoritative delivered population is 100 and all three clickers are part of it, the delivered click rate is 3%. A no-action row alone does not establish delivery. Mark a rate unavailable when its approved denominator is missing. Reconcile the pilot against the ZenGuide view for the same campaign GUID, population, cutoff, time zone, and metric definitions.

## Questions to ask Proofpoint

Start with the first three. Each answer changes what we build or what we can safely claim in the dashboard.

| Ask this | What we know and why it matters |
| --- | --- |
| “Can you walk us through one completed post-pathway simulation and show the exact endpoint and fields for campaign GUID, pathway linkage, completion status, and completion timestamp? Can we filter directly by GUID?” | The starter selects by name and checks the returned GUID. A stable ID, linkage, and completion signal let us automate selection and avoid mixing same-name campaigns. |
| “Which API field or endpoint should we use to reproduce delivered recipients in the ZenGuide UI? How are no-action, bounced, excluded, and masked users represented?” | We can count events and identifiable users today. A delivered-rate denominator has to come from a documented, matching population. |
| “After a campaign is marked complete, how long can results still change? Is there an updated-since filter, and which timestamp and time zone does it use?” | The job needs a reporting cutoff and a correction window. Those decisions determine whether we reread full campaigns or can refresh incrementally. |
| “For large campaigns, what page size and ordering are supported? Can records move between pages, and what are the rate limits and retry headers?” | The starter increments numbered pages and stops on failure or the cap. Stable ordering, record IDs, and throttling guidance shape safe retries and reconciliation. |
| “What permission does an unattended reporting token need, how long does it last, and how do we rotate it without interrupting pulls?” | The code sends a bearer JWT. Token issuance, minimum scope, renewal, and recovery need an operational owner. |
| “Could you provide a sanitized response and its matching ZenGuide UI totals, including one repeat interaction and one masked or no-action record?” | A paired example lets us test field mapping and metric parity before anyone makes a decision from the dashboard. |

## Questions to ask Akif and the internal team

| Ask this | Recommended starting point |
| --- | --- |
| “Who will use the dashboard, and what decision should they be able to make with it?” | Start with campaign-level trends for the reporting owner. Agree on the audience and access before adding breakdowns. |
| “Which report is our source of truth, and who approves the definitions for clicks, delivery, and completion?” | Pick one ZenGuide view and one owner. Decide whether comparing outcomes before and after training is part of the pilot or a later phase. |
| “How fresh does the data need to be after campaign completion, and how long do we allow for corrections?” | Set the refresh goal after confirming Proofpoint’s data latency. Show the source cutoff and last successful refresh in the dashboard. |
| “Which BI platform and managed connection are already approved, and who owns its refresh and data access?” | Use the existing approved platform. Give it read access to the aggregate reporting dataset and assign an alert owner for failed runs. |

Leave the meeting with one pilot campaign, one reference UI report, an agreed list of metrics, and named owners for the API contract, AWS job, and BI refresh.

## Wording to send Proofpoint after the meeting

> Hi, thanks for confirming that scheduled reporting is supported. Akif and I are scoping a pilot around one completed post-pathway simulation. Could you share the applicable endpoint specification and a sanitized example with matching ZenGuide report totals? We’d like to confirm the campaign GUID and pathway relationship, the completion signal and timing of late updates, and the source for delivered-recipient counts. A short walkthrough of one campaign would help us validate the design before we automate it.

Generate the visual from the [paste-ready Lucidchart prompt](lucidchart-prompt.md).
