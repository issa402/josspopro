# Python source, line by line

Start in [main.py](../main.py) for the Mac terminal entry point or [aws_handler.py](../aws_handler.py) for the AWS entry point. Both call the same API and workbook code. The linked numbers below refer to source lines. Blank lines separate sections, and closing brackets or parentheses are grouped with the expression they end.

In Mac Terminal, open a second window and run `nl -ba main.py` from the repository root to display line numbers. For an end-to-end run with fake data, use the [Mac learning lab](mac-learning-lab.md).

- Entry points — [main.py](#mainpy), [aws_handler.py](#aws_handlerpy), [api_lab.py](#api_labpy)
- Shared code — [proofpoint_client.py](#proofpoint_clientpy), [report.py](#reportpy)
- Verification — [Python tests](#python-tests)

## main.py

The local entry point converts terminal arguments into a one-row probe or an Excel report. [Read the source](../main.py).

| Lines | What the code does |
| --- | --- |
| [1](../main.py#L1) | The module docstring labels this file as the CLI entry point. |
| [3–6](../main.py#L3-L6) | `argparse` reads terminal arguments. `Sequence` describes the optional collection of argument strings. `getpass` prompts for a credential without normal terminal echo. `Path` represents filesystem paths. |
| [8–9](../main.py#L8-L9) | Imports the shared API client and workbook-writing function from this repo. |
| [12–13](../main.py#L12-L13) | `build_parser` creates and describes a parser. The return annotation tells readers and tooling what kind of object comes back. |
| [14](../main.py#L14) | A positional argument chooses `probe` or `report`. The parser rejects values outside those choices. |
| [15](../main.py#L15) | Requires the ZenGuide tenant region and limits it to the five region codes shown. |
| [16](../main.py#L16) | Requires a campaign name. Quote a name with spaces in Terminal so the shell treats it as one argument. |
| [17–18](../main.py#L17-L18) | Creates an optional output switch, converts its value to a `Path`, sets the default workbook path, and returns the parser. |
| [21–22](../main.py#L21-L22) | `run` takes explicit arguments for tests or uses the process arguments when the parameter is `None`. Parsed switches become attributes on `args`. |
| [23–24](../main.py#L23-L24) | Prompts for the Results API JWT and builds the shared client with that token and the selected tenant region. |
| [25–29](../main.py#L25-L29) | For a probe, requests a page size of one, prints the number of returned rows and whether the next-page marker is truthy, and returns success code `0`. |
| [30–32](../main.py#L30-L32) | For the report command, writes the workbook, prints the returned path, and returns success. Exceptions leave this path before it prints success. |
| [35–36](../main.py#L35-L36) | When Python runs this file directly, the entry-point guard calls `run` and uses its integer result as the process exit code. Importing the module leaves the application idle. |

## aws_handler.py

Lambda calls `aws_handler.lambda_handler` with a JSON event and invocation context. Terraform wires its configuration, and the Python code makes the reporting calls. [Read the source](../aws_handler.py).

| Lines | What the code does |
| --- | --- |
| [1](../aws_handler.py#L1) | Describes this module as the Lambda adapter. |
| [3–7](../aws_handler.py#L3-L7) | Loads JSON parsing, the environment mapping, a mapping type annotation, filesystem paths, and temporary-directory cleanup from Python's standard library. |
| [9](../aws_handler.py#L9) | Imports the AWS SDK. |
| [11–12](../aws_handler.py#L11-L12) | Reuses the local CLI's API client and report builder. |
| [15–19](../aws_handler.py#L15-L19) | A private helper reads an environment variable, uses an empty string when absent, strips whitespace, raises an error naming a missing setting, and returns the value otherwise. |
| [22–23](../aws_handler.py#L22-L23) | Starts the secret reader and calls Secrets Manager's `GetSecretValue` using the configured secret ID. AWS SDK failures propagate. |
| [24–28](../aws_handler.py#L24-L28) | Parses `SecretString` as JSON and extracts `jwt`. Missing keys, unexpected container types, or invalid JSON all become a consistent error. `from None` suppresses the original exception context in the displayed traceback. |
| [29–31](../aws_handler.py#L29-L31) | Requires a nonblank string and returns its trimmed value. The vendor endpoint performs authentication when the client sends it. |
| [34–35](../aws_handler.py#L34-L35) | Defines the function Lambda invokes and documents its expected job. The annotation describes the mapping it returns on success. |
| [36–39](../aws_handler.py#L36-L39) | Reads `campaign_name` from a dictionary, trims it when it is a string, and rejects missing or blank names before calling AWS. |
| [41–44](../aws_handler.py#L41-L44) | Reads the secret reference, ZenGuide region, destination bucket, and S3 encryption key reference. The JWT itself is retrieved separately at runtime. |
| [45–47](../aws_handler.py#L45-L47) | Gets the AWS invocation ID from context and checks that it is a nonblank string. |
| [49–50](../aws_handler.py#L49-L50) | Creates the API client using the fetched JWT and builds an object key under `proofpoint-reports/` from the invocation ID. A new invocation can create a new object. |
| [51–53](../aws_handler.py#L51-L53) | Creates temporary space under Lambda's `/tmp`, runs the report writer there, and opens the result in binary-read mode. The nested context managers close the file and clean the directory. |
| [54–57](../aws_handler.py#L54-L57) | Requests an S3 upload to the configured bucket and object key using the open workbook stream. |
| [58–61](../aws_handler.py#L58-L61) | Labels the file as an XLSX workbook and requests server-side KMS encryption with the configured key. |
| [62](../aws_handler.py#L62) | Returns the successful status and object location to the caller. |

## api_lab.py

This standalone practice client uses a public HTTP echo service and synthetic request values. It gives you a small example to understand before the vendor API. [Read the source](../api_lab.py).

| Lines | What the code does |
| --- | --- |
| [1](../api_lab.py#L1) | States that this is an HTTP exercise with synthetic data. |
| [3–5](../api_lab.py#L3-L5) | Imports `sys` for the command-line flags and `requests` for HTTP. |
| [7–9](../api_lab.py#L7-L9) | Sets the endpoint, a dictionary containing the practice campaign and numbered page, and the JSON response preference. |
| [12–14](../api_lab.py#L12-L14) | Defines `run` with sending off by default, prepares a GET request, and prints the method and encoded URL. Preparing the request is local. |
| [15–16](../api_lab.py#L15-L16) | Returns early in preview mode. |
| [17–18](../api_lab.py#L17-L18) | Sends the practice GET when enabled, using connect and read timeouts, then prints the HTTP status code. |
| [19–20](../api_lab.py#L19-L20) | Checks for an HTTP error, decodes the JSON, and prints the parameters echoed in the `args` field. |
| [23–24](../api_lab.py#L23-L24) | When run directly, checks for `--send` in the command-line arguments and passes the resulting Boolean to `run`. |

## proofpoint_client.py

One client instance represents one regional ZenGuide tenant. `fetch_page` makes a request and `iter_events` streams rows across pages. [Read the source](../proofpoint_client.py).

| Lines | What the code does |
| --- | --- |
| [1](../proofpoint_client.py#L1) | Identifies the vendor and purpose of the client. |
| [3–5](../proofpoint_client.py#L3-L5) | Imports JSON encoding, collection interfaces for annotations, and helpers that define the client record and its fields. |
| [7](../proofpoint_client.py#L7) | Imports the HTTP library. |
| [9–15](../proofpoint_client.py#L9-L15) | Maps each of the US, EU, AP, CA, and IN tenant codes to the exact host configured in the starter. The mapping restricts which host can receive the bearer credential. |
| [18–23](../proofpoint_client.py#L18-L23) | Declares a dataclass with a generated constructor, frozen fields, and fixed attribute slots. It stores the region and JWT. `repr=False` keeps the JWT out of the generated object representation. |
| [25–27](../proofpoint_client.py#L25-L27) | The generated constructor calls `__post_init__`. It trims both strings, uppercases the region, and maps wrong input types to empty strings for validation. |
| [28–31](../proofpoint_client.py#L28-L31) | Rejects unsupported regions and empty or whitespace-containing tokens. Paste the raw JWT without the `Bearer` prefix. |
| [32–33](../proofpoint_client.py#L32-L33) | Uses `object.__setattr__` inside setup to store the validated values on the otherwise frozen object. |
| [35–37](../proofpoint_client.py#L35-L37) | The property assembles the HTTPS URL from the regional host and `/api/reporting/phishing`. Callers read `client.url` like an attribute. |
| [39–43](../proofpoint_client.py#L39-L43) | `fetch_page` defaults to page 1 with up to 100 rows, normalizes a campaign string, and rejects an empty name before making a request. |
| [44–47](../proofpoint_client.py#L44-L47) | Validates a positive integer page number and a page size from 1 through 100. It explicitly rejects Boolean values because Python treats `bool` as a subclass of `int`. |
| [49](../proofpoint_client.py#L49) | Builds the authorization and response preference headers. |
| [50–55](../proofpoint_client.py#L50-L55) | Serializes a one-element campaign-name list to JSON for the filter, requests inclusion of no-action rows, and supplies the page number and size as query parameters. These are the starter's requested API fields. |
| [56–63](../proofpoint_client.py#L56-L63) | Sends a GET to the configured host with those headers and parameters. The timeout pair covers connecting and waiting for data. Redirect following is disabled. |
| [64–65](../proofpoint_client.py#L64-L65) | Converts request-library failures into a general connection error and suppresses the original traceback context. |
| [67–68](../proofpoint_client.py#L67-L68) | Rejects statuses other than HTTP 200 and identifies the status and page number for troubleshooting. |
| [69–72](../proofpoint_client.py#L69-L72) | Parses the response body as JSON and reports a readable error if decoding fails. |
| [73–79](../proofpoint_client.py#L73-L79) | Requires a dictionary response with a `data` list and a `links` dictionary, then returns the page. Row-level validation belongs to `report.py`. |
| [81–84](../proofpoint_client.py#L81-L84) | Declares a generator yielding mapping-like rows, with a default safety cap of 100 pages. Rejects a nonpositive, Boolean, or noninteger cap. The function starts executing when a caller consumes the generator. |
| [85–88](../proofpoint_client.py#L85-L88) | Counts from page 1 through the cap, fetches each page, gets its rows, and interprets `links.next` as a Boolean. It uses the marker to decide whether to increment the page number. |
| [89–90](../proofpoint_client.py#L89-L90) | Stops with an error if an empty page claims another page exists. |
| [91–93](../proofpoint_client.py#L91-L93) | `yield from` gives the caller each row on this page. If there is no next marker, returning ends iteration successfully. |
| [94](../proofpoint_client.py#L94) | If the loop exhausts the cap while more pages remain, raises an error. This distinction keeps a partial pull from looking complete. |

## report.py

Transforms rows into immutable, campaign-level counts and writes an Excel sheet. The workbook starts after the report finishes consuming and validating the API results. [Read the source](../report.py).

| Lines | What the code does |
| --- | --- |
| [1](../report.py#L1) | Describes validation, aggregation, and workbook generation. |
| [3–6](../report.py#L3-L6) | Loads collection interfaces, the dataclass decorator, `reduce` to fold input rows into a running result, and the filesystem path type. |
| [8](../report.py#L8) | Imports XlsxWriter to produce XLSX files. |
| [11–16](../report.py#L11-L16) | Defines a frozen, slotted metric record with one event label and three integers. The integers count rows, distinct identifiable users, and unidentified rows. |
| [19–23](../report.py#L19-L23) | Defines a frozen, slotted summary containing the normalized campaign name, one GUID, and a tuple of event-type metrics. |
| [26](../report.py#L26) | Names a four-part accumulator type. It holds IDs, row counts by event label, unique identifiable-user sets by label, and unidentified counts by label. |
| [29–30](../report.py#L29-L30) | A private function takes one row and the current accumulator, then unpacks all four parts into named variables. |
| [31–34](../report.py#L31-L34) | Checks that the incoming row and its `attributes` value behave like dictionaries. An absent or malformed attributes object raises an error. |
| [35–36](../report.py#L35-L36) | Rejects a row whose campaign name differs from the requested campaign. |
| [38–41](../report.py#L38-L41) | Reads and trims the `campaign_guid` field. Missing, non-string, and blank IDs fail validation. |
| [42–44](../report.py#L42-L44) | Adds the ID to a fresh set with the union operator. Two distinct IDs mean that the name matched more than one campaign. |
| [46–49](../report.py#L46-L49) | Reads and trims the event label, uses `Unknown` for a missing or blank label, and creates an updated mapping with that label's event-row count raised by one. |
| [51–55](../report.py#L51-L55) | Normalizes a string identifier by trimming and case-folding it. When it contains a non-asterisk character, adds it to the label's set and returns the updated tuple. Adding an existing identifier again preserves the unique count. |
| [56–61](../report.py#L56-L61) | For a blank, missing, non-string, or all-asterisk identifier, keeps the unique set intact and returns a new mapping with that label's unidentified-row count raised by one. |
| [64–68](../report.py#L64-L68) | `summarize_events` accepts any iterable of rows, including the client's generator, then normalizes and validates the campaign input. |
| [69–74](../report.py#L69-L74) | Starts with one empty set and three empty mappings. `reduce` calls the anonymous function for every row in order. That function applies `_add_event` with the campaign captured from the enclosing function. The final tuple is unpacked into four values. |
| [75–76](../report.py#L75-L76) | Rejects zero returned rows, so the caller receives an explicit failure for an empty dataset. |
| [77–85](../report.py#L77-L85) | Builds one `EventMetric` per sorted event label. It takes the row count directly, counts members of the unique-user set, and defaults the unidentified count to zero when absent. The outer `tuple` collects the records into an immutable sequence. |
| [86](../report.py#L86) | Returns the campaign summary and obtains its single validated GUID from the set. |
| [89–93](../report.py#L89-L93) | `write_report` consumes all rows into a summary, converts the destination to a `Path`, and creates missing parent directories. A pagination or validation exception occurs before this code opens the workbook. |
| [94–98](../report.py#L94-L98) | Opens the workbook within a context manager that closes it on exit, creates the summary sheet, sets column widths, and defines a bold blue header style. |
| [99–102](../report.py#L99-L102) | Writes the campaign label and actual name in A1/B1, then the GUID label and value in A2/B2. API-provided text is written as text. |
| [103–113](../report.py#L103-L113) | Writes four column headings starting at A4. The library counts from zero, so row index 3 is the fourth spreadsheet row. |
| [114–118](../report.py#L114-L118) | Starts the metric loop at zero-based row 4 and writes the event label followed by three numeric counts in matching columns. |
| [119–120](../report.py#L119-L120) | Freezes the first four spreadsheet rows, closes the workbook when leaving the context, and returns the destination path. |

## Python tests

In these files, `unittest.TestCase` provides assertions and test discovery. `Mock` is a programmable stand-in that records calls. `patch` swaps the named dependency temporarily. With stacked decorators, the bottom-most patch supplies the first mock argument after `self`. An `if __name__ == "__main__"` guard starts the test runner when the file is executed directly. From the repo root, run `python -m unittest discover -s tests -v` after activating the virtual environment.

### test_api_lab.py

Verifies both modes of the HTTP learning command. [Read the test file](../tests/test_api_lab.py).

| Lines | What the code does |
| --- | --- |
| [1–4](../tests/test_api_lab.py#L1-L4) | Imports the standard test runner, test doubles, and module under test. |
| [7–13](../tests/test_api_lab.py#L7-L13) | Defines a discoverable test class, replaces printing and the outgoing GET, calls preview mode, verifies zero GET calls, and checks that the second printed argument contains the encoded campaign. |
| [15–21](../tests/test_api_lab.py#L15-L21) | Patches the same two boundaries for send mode. Configures a fake HTTP 200 response and the JSON returned by the practice server. |
| [23–26](../tests/test_api_lab.py#L23-L26) | Executes the send branch, checks that it calls the response's HTTP error check once, and verifies it prints the status. |
| [29–30](../tests/test_api_lab.py#L29-L30) | Runs this file's tests when executed directly. |

### test_aws_handler.py

Verifies the Lambda event, environment, secret, and upload contracts with test doubles for AWS. [Read the test file](../tests/test_aws_handler.py).

| Lines | What the code does |
| --- | --- |
| [1–7](../tests/test_aws_handler.py#L1-L7) | Imports JSON for the fake secret, the environment mapping, test APIs, `SimpleNamespace` for an object with an invocation-ID attribute, and the Lambda handler. |
| [10–15](../tests/test_aws_handler.py#L10-L15) | Defines the suite and iterates over three bad campaign payloads. Each `subTest` labels one case. `assertRaisesRegex` checks the exception type and message. |
| [17–26](../tests/test_aws_handler.py#L17-L26) | Temporarily replaces the environment with four fake configuration values. `clear=True` isolates the test from the real environment and patching restores it after the test. |
| [27–30](../tests/test_aws_handler.py#L27-L30) | Replaces workbook generation, client construction, and the AWS SDK client factory with mocks passed into the test method. |
| [31–34](../tests/test_aws_handler.py#L31-L34) | Creates two mocks, gives Secrets Manager a fake JSON token response, and routes client requests by service name to either the secrets or storage mock. |
| [36–38](../tests/test_aws_handler.py#L36-L38) | Defines a stub report writer that puts placeholder bytes at the path passed by the handler and returns the path. That lets the handler exercise real file opening. |
| [40–41](../tests/test_aws_handler.py#L40-L41) | Routes the report mock to the stub and invokes the handler with the fake event and context. |
| [43–44](../tests/test_aws_handler.py#L43-L44) | Checks the client received the expected region and token, then reads the named arguments passed to S3. |
| [45–49](../tests/test_aws_handler.py#L45-L49) | Checks the bucket, request-specific key, encryption mode, KMS key, and success status. These assertions check the request the SDK would receive. |
| [51–61](../tests/test_aws_handler.py#L51-L61) | Recreates the isolated fake environment and replaces the AWS client factory for the failure case. |
| [62–65](../tests/test_aws_handler.py#L62-L65) | Returns a JSON object without a `jwt` field, then checks that calling the handler raises the expected validation error. |
| [68–69](../tests/test_aws_handler.py#L68-L69) | Starts the test runner if invoked directly. |

### test_end_to_end.py

Runs the real CLI, client, and Excel writer together while mocking the prompt and HTTP. [Read the test file](../tests/test_end_to_end.py).

| Lines | What the code does |
| --- | --- |
| [1–6](../tests/test_end_to_end.py#L1-L6) | Imports temporary workspace tools, test assertions and mocks, and the CLI module. |
| [9–12](../tests/test_end_to_end.py#L9-L12) | Defines the suite and replaces the credential prompt and outbound HTTP call. The prompt mock supplies a dummy token. |
| [13–14](../tests/test_end_to_end.py#L13-L14) | Creates an HTTP response double with success status 200. |
| [15–28](../tests/test_end_to_end.py#L15-L28) | Builds a JSON-decoded fixture with one synthetic row, one click label, one participant, and no next page. The patched GET returns the configured response. |
| [30–42](../tests/test_end_to_end.py#L30-L42) | Creates an automatically cleaned directory, forms the output path, and passes ordinary report command arguments to `main.run`. |
| [44–46](../tests/test_end_to_end.py#L44-L46) | Checks for exit code 0, the ZIP signature used by XLSX files, and the actual first-page query argument. |
| [49–50](../tests/test_end_to_end.py#L49-L50) | Starts this file's test runner when executed directly. |

### test_main.py

Verifies the two CLI branches in isolation. [Read the test file](../tests/test_main.py).

| Lines | What the code does |
| --- | --- |
| [1–5](../tests/test_main.py#L1-L5) | Imports the test runner, filesystem path type, patching, and the CLI module. |
| [8–12](../tests/test_main.py#L8-L12) | Declares the test class, replaces credential input, client construction, and printing, and defines the probe test. |
| [13–16](../tests/test_main.py#L13-L16) | Gives the probe a one-row fake result with a next-page marker, runs the command, and checks the successful exit and printed row count. |
| [18–21](../tests/test_main.py#L18-L21) | Patches the credential prompt and client again, plus the report writer, which returns a canned destination path. |
| [22–24](../tests/test_main.py#L22-L24) | Runs report mode and checks that the CLI returns success and calls the writer once with the created client, campaign, and parsed `Path`. |
| [27–28](../tests/test_main.py#L27-L28) | Starts test discovery for direct execution. |

### test_proofpoint_client.py

Checks input validation, outbound request arguments, bad responses, pagination, and the safety cap. [Read the test file](../tests/test_proofpoint_client.py).

| Lines | What the code does |
| --- | --- |
| [1–6](../tests/test_proofpoint_client.py#L1-L6) | Imports testing and mocking tools, `requests` for a simulated timeout exception, and the API client. |
| [9–13](../tests/test_proofpoint_client.py#L9-L13) | Defines a response factory. Each call creates a fresh mock, sets its HTTP status, configures what `json()` returns, and gives the mock back. |
| [16–21](../tests/test_proofpoint_client.py#L16-L21) | Defines the suite and verifies unsupported regions and the accidental `Bearer` prefix produce the intended validation errors. |
| [23–28](../tests/test_proofpoint_client.py#L23-L28) | Uses a configured client and four named subcases to check blank campaigns, page zero, and page sizes below and above the allowed range. |
| [30–35](../tests/test_proofpoint_client.py#L30-L35) | Replaces the outbound GET, gives it a valid empty page, and requests one row with padded region and campaign inputs to exercise normalization. |
| [37–45](../tests/test_proofpoint_client.py#L37-L45) | Checks the empty page, outbound URL, bearer header, serialized campaign filter, no-action flag, page size, timeouts, and disabled redirects. |
| [47–51](../tests/test_proofpoint_client.py#L47-L51) | Makes the GET raise a simulated timeout, checks the public error message, and verifies the underlying exception text is absent from that message. |
| [53–58](../tests/test_proofpoint_client.py#L53-L58) | Patches the GET for a set of failure checks and confirms an HTTP 429 becomes a readable runtime error. |
| [60–63](../tests/test_proofpoint_client.py#L60-L63) | Returns HTTP 200 but makes JSON decoding fail, then checks the invalid-JSON error. |
| [65–68](../tests/test_proofpoint_client.py#L65-L68) | Tries non-dictionary payload, non-list rows, and non-dictionary links. All must fail the same structural contract. |
| [70–75](../tests/test_proofpoint_client.py#L70-L75) | Supplies an ordered sequence of two fake responses. The first advertises page two and the second ends the listing. |
| [77–80](../tests/test_proofpoint_client.py#L77-L80) | Converts the generator to a list to consume it, then checks both row IDs and both outgoing page numbers in order. |
| [82–86](../tests/test_proofpoint_client.py#L82-L86) | Returns an empty page with a next marker and checks that iteration raises the empty-page error. |
| [88–90](../tests/test_proofpoint_client.py#L88-L90) | Returns one page that advertises more results, then sets the cap to one and checks the limit failure. |
| [92–93](../tests/test_proofpoint_client.py#L92-L93) | Consumes an iterator with an invalid zero cap to trigger and check input validation. |
| [96–97](../tests/test_proofpoint_client.py#L96-L97) | Starts the tests for direct execution. |

### test_report.py

Checks aggregation, ambiguous campaign IDs, workbook output, and failure before publication. [Read the test file](../tests/test_report.py).

| Lines | What the code does |
| --- | --- |
| [1–7](../tests/test_report.py#L1-L7) | Imports temporary file tools, the test framework, path support, report functions, and sets the common practice campaign name. |
| [10–23](../tests/test_report.py#L10-L23) | A fixture helper gives each argument a synthetic default and returns a dictionary with the same nested attributes shape the report expects. Explicit arguments can model missing users or bad campaign IDs. |
| [26–31](../tests/test_report.py#L26-L31) | `FakeClient` stores supplied rows in a tuple and yields them through the same `iter_events` method used by production code. This version has no network dependency. |
| [34–45](../tests/test_report.py#L34-L45) | Defines the suite and summarizes a set of practice rows with a repeated identifier in different casing, a second user, a masked user, and an unknown event with missing identity. |
| [47–51](../tests/test_report.py#L47-L51) | Checks the GUID, finds the metric record for each event type via generator expressions, and compares the exact triples of rows, identifiable users, and unidentified rows. |
| [53–60](../tests/test_report.py#L53-L60) | Defines failure fixtures for empty data, missing attributes, wrong campaign name, missing GUID, and two GUIDs for one name. |
| [61–64](../tests/test_report.py#L61-L64) | Iterates through each fixture and checks the associated `ValueError` with an individually named subtest. |
| [66–69](../tests/test_report.py#L66-L69) | Writes a report from a fake client into a nested path inside a temporary directory. |
| [71–73](../tests/test_report.py#L71-L73) | Checks that the writer returns the path, creates the file, and produces the leading bytes of a ZIP container. |
| [75–79](../tests/test_report.py#L75-L79) | Defines a broken client whose generator yields one row and raises on the next iteration, simulating a later page failure. |
| [81–85](../tests/test_report.py#L81-L85) | Calls the writer with a fresh path and checks that the error propagates and the output file was never created. |
| [88–89](../tests/test_report.py#L88-L89) | Runs the tests when the file is executed directly. |

## Check that you can trace one job

1. Start with the event or CLI flags and name the line that establishes the campaign.
2. Find where the JWT becomes an authorization header and where the output bucket receives only the workbook.
3. Explain how `links.next` changes the client loop and why a page-two error leaves the report writer without a completed summary.
4. Follow the duplicate and masked-user test through the report accumulator, and predict the three worksheet counts before running the test.
