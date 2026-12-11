# Lucidchart prompt for the ZenGuide reporting pipeline

Open Lucidchart, select Lucid AI in the toolbar, and paste the text inside the block below. The prompt uses generic labels suitable for a design discussion. [Lucid AI diagram instructions](https://help.lucid.co/hc/en-us/articles/30324063850516-Generate-a-diagram-with-AI-in-Lucidchart)

```text
Create a left-to-right architecture diagram titled “ZenGuide post-pathway phishing reporting”. Use two horizontal bands. Use solid blue for code in the repository and dashed green for proposed additions. Give the live vendor API and AWS deployment a “validation pending” badge. Use four columns: Trigger and configuration, ZenGuide source, Python processing, and Outputs.

Top band — Current starter code
1. Place “Local operator” and “Lambda invocation with campaign_name” in Trigger and configuration. Connect Local operator to “main.py: probe or report; JWT via hidden prompt”. Connect Lambda invocation to “aws_handler.py: lambda_handler”. Draw a separate arrow from AWS Secrets Manager to aws_handler.py labeled “GetSecretValue → JWT”.
2. Both entry points connect to “proofpoint_client.py: ProofpointClient”. Put “ZenGuide Results API” in the ZenGuide source column. Draw a request arrow from the Python client to ZenGuide labeled “HTTPS GET /api/reporting/phishing; bearer JWT; campaign-name filter; page number and size”. Draw a response arrow back labeled “JSON data[] and links.next”. Add a note: “Probe requests one row. Report works through all pages with a page limit.”
3. Connect the Python client to “report.py: validate campaign GUID and summarize events”. Label the arrow “event rows”. In the report box list “event rows, distinct identifiable users per event type, masked or missing ID rows”.
4. Branch from report.py to “Local Excel workbook” and to “Lambda temporary Excel → private S3 workbook (SSE-KMS)”. Add a solid blue “Terraform pilot” enclosure around Lambda, its log group and role, and the report bucket and key. Add “EventBridge Scheduler (disabled by default)” as an alternate trigger in that enclosure. Keep AWS deployment marked as pending.

Bottom band — Proposed dashboard pipeline
5. Draw “EventBridge Scheduler” → “Lambda reporting job”. Label the trigger “approved refresh cadence”. Place “approved pilot campaign input” beside the job and add a dotted future input labeled “campaign discovery or completion signal — confirm with Proofpoint”. Show that the job reuses the Python API client and summary logic above.
6. Connect the job to a decision diamond “Complete pull and valid campaign summary?” Yes → “Versioned aggregate snapshot in private S3”. No → “Record run failure and alert operator”. Add a note: “On failure, keep the last successful snapshot and show its freshness.”
7. Connect “Private S3 aggregate snapshots” → “Athena / approved query layer” → “Power BI or approved BI platform” → “Authorized dashboard viewers”. Label the final view “campaign trends, reporting cutoff, data freshness”. Draw an optional arrow from the validated summary to an Excel export, with a note that the two outputs share metric definitions.
8. Add a small sidebar titled “Decisions to confirm” with four items: campaign completion signal, authoritative delivery denominator, pagination and rate limits, and BI access and refresh ownership. Show training or pathway data as an optional vendor source whose endpoint and join key need confirmation. Keep it outside the pilot flow.

Draw credentials flowing only to the reporting job and the ZenGuide API request. Show employee identifiers being used in memory for counting. Show only aggregates flowing to the reporting store and dashboard. Include a legend for present code, proposed additions, and pending validation.
```

When reviewing the result, follow one event from the API response to a dashboard number. Then follow a failed run to the previous published snapshot. Both paths should be visible.
