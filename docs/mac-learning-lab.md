# Mac learning lab: from API request to dashboard

By the end you’ll have opened an Excel report generated from two simulated API pages, seen a bad run fail, and explained what you need from Proofpoint before your dashboard can publish a click rate. Work through the stages in order. Everything through stage 5 uses synthetic data.

## 1. Get your bearings in Terminal

Follow the [macOS setup](../README.md#install-on-macos) once. Then open Terminal in the cloned `josspopro` folder and run:

```zsh
pwd
ls
source .venv/bin/activate
python -c 'import sys; print(sys.executable)'
python main.py --help
```

Your current folder should end in `josspopro`. Your Python path should end in `.venv/bin/python`. The help screen comes from `argparse` in [main.py](../main.py). It shows two commands. `probe` checks a small response. `report` pulls every page and writes Excel.

**Practice:** Find the default workbook path in `main.py`. Explain how a value typed after `--campaign` becomes `args.campaign` in Python.

## 2. Read an HTTP request before it goes anywhere

```zsh
python api_lab.py
```

Expected: `GET https://httpbin.org/get?campaign=Practice+Campaign&page=1`.

Point at the method (`GET`), host (`httpbin.org`), path (`/get`), and parameters after `?`. Open [api_lab.py](../api_lab.py) and find the dictionary that supplied those parameters. It has two keys and the library encodes their values into the URL.

**Practice:** Change `Practice Campaign` in `api_lab.py` to `Security & Training`. Predict what happens to the ampersand before running the command again. Look for `%26`. Restore the original text in your editor when done.

Now open [proofpoint_client.py](../proofpoint_client.py) and find the regional host, the `Authorization` header, the campaign filter, and the page parameters. Explain where the JWT goes. Think of it like a password for the reporting API and keep it out of URLs, logs, and practice data.

## 3. Generate a workbook offline

Paste this whole block into Mac Terminal from the repo folder. The shell runs the Python between the two `PY` markers. The command uses the real project’s CLI, pagination, report math, and Excel writer. The mock supplies the HTTP replies and a dummy credential.

```zsh
python - <<'PY'
from unittest.mock import Mock, patch

import main

campaign = "Practice Campaign"

def event(kind, user):
    return {"attributes": {
        "campaignname": campaign,
        "campaign_guid": "practice-guid",
        "eventtype": kind,
        "useremailaddress": user,
    }}

def page(rows, next_link):
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"data": rows, "links": {"next": next_link}}
    return response

first = page([event("Clicked", "alex@example.test"),
              event("Clicked", "ALEX@example.test")], "page-2")
second = page([event("Clicked", "sam@example.test"),
               event("Clicked", "***"),
               event("Reported", "alex@example.test")], None)

with patch("main.getpass", return_value="demo-token"):
    with patch("proofpoint_client.requests.get", side_effect=[first, second]) as get:
        main.run(["report", "--region", "US", "--campaign", campaign,
                  "--output", "output/learning-lab.xlsx"])
        pages = [call.kwargs["params"]["page[number]"] for call in get.call_args_list]
        print("Pages requested:", pages)
PY
open output/learning-lab.xlsx
```

You should see `Pages requested: [1, 2]`. The workbook opens in your default spreadsheet app. If you have no associated app, `open output` shows it in Finder.

| Event type | Event rows | Distinct identifiable users | Masked or missing ID rows |
| --- | ---: | ---: | ---: |
| Clicked | 4 | 2 | 1 |
| Reported | 1 | 1 | 0 |

**Explain the math:** The two spellings of Alex count as two rows and one person. The masked row counts as an event, but its identity cannot be counted. Alex also reported the simulation, so adding the distinct-user counts across event types would count Alex twice.

**Trace the code:** `main.run()` reads the options → `write_report()` consumes `iter_events()` → `fetch_page()` gets page 1 and page 2 → `summarize_events()` groups the rows → XlsxWriter saves the workbook. In the fixture, `data` is a list, each event is a dictionary, and `links.next` tells the client whether to request another numbered page.

## 4. Break a run and read the failure

Copy the block from stage 3 again. Before running it:

1. Add `second.status_code = 429` right below the definition of `second`.
2. Change the output path to `output/learning-lab-failed.xlsx`. Use a fresh filename if that path already exists.
3. Omit the final `open` command. Run the rest, then run `ls output`.

Expect `Proofpoint returned HTTP 429 on page 2.` The new file should be absent. The earlier successful workbook should still be there. The report waits for the complete pull before it opens the destination workbook.

Try a different failure by restoring HTTP 200 and inserting `second.json.return_value["data"][0]["attributes"]["campaign_guid"] = "another-guid"` after defining `second`. Predict why a different GUID should stop publication even when both pages return HTTP 200.

## 5. Prove a change with a test

```zsh
python -m unittest discover -s tests -p 'test_report.py' -v
python -m unittest discover -s tests -v
```

Open [tests/test_report.py](../tests/test_report.py) and find the test that uses `FakeClient`. It supplies rows directly to the report, so you can focus on validation and counting. [The end-to-end test](../tests/test_end_to_end.py) patches the HTTP call farther out and exercises the CLI too.

**Practice:** Add a test method to `ReportTests`. Pass `[event(user="***"), event(user="***")]` to `summarize_events()`. First write a deliberately incorrect expectation of one distinct user and run the focused suite. Read the failure and explain it. Correct the expectation to zero and assert that there are still two event rows and two unidentified rows. Run the full suite.

## 6. Move from the practice run to a real pilot

Once you have an approved Results API JWT and one known, completed simulation, start with the one-row probe. Use `US` only for a US ZenGuide tenant.

```zsh
python main.py probe --region US --campaign "Exact campaign name"
python main.py report --region US --campaign "Exact campaign name" --output output/pilot.xlsx
```

The probe establishes whether that request works for your tenant. Compare the resulting workbook against the same ZenGuide campaign, population, and reporting cutoff. Review the [meeting questions](dashboard-meeting-brief.md) for any mismatch.

**Dashboard checkpoint:** Say you have four click rows, two identifiable clickers, and no confirmed delivered-recipient count. You can show the observed counts and label the click rate unavailable. If Proofpoint confirms 100 delivered recipients and both clickers are in that population, the identifiable-clicker rate for that denominator is 2%. Agree with the reporting owner on how masked rows affect a published rate.

**AWS checkpoint:** Draw EventBridge Scheduler → Lambda → ZenGuide → aggregate output. Put Secrets Manager beside Lambda for the JWT and private S3 after the report for storage. Point to [aws_handler.py](../aws_handler.py) and explain how it reuses the local code. Then add the proposed dashboard query layer after S3. The starter writes Excel today. The aggregate dataset and dashboard are the next build. [Diagram prompt](lucidchart-prompt.md) · [AWS operations guide](aws-operations.md)

## Capstone: give a five-minute demo

1. Prepare a request without sending it and identify the method, URL, and parameters.
2. Generate the synthetic workbook and explain how page 2 gets requested.
3. Reconcile the workbook numbers by hand and show why the failed run creates no new report.
4. Describe one live pilot and ask which API field or report provides the delivered population.
5. Pick your first extension. Try a JSON export of `CampaignSummary` that matches the Excel counts. Start with a synthetic test and check that the JSON contains aggregate fields without participant identifiers. [More extension exercises](exercises-and-extensions.md)
