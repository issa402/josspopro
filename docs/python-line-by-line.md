# Python source, line by line

Start in [main.py](../main.py) for the Mac terminal entry point or [aws_handler.py](../aws_handler.py) for the AWS entry point. Both call the same API and workbook code. The linked numbers below refer to source lines and include the inline explanations. Blank lines separate sections, and closing brackets or parentheses are grouped with the expression they end.

In Mac Terminal, open a second window and run `nl -ba main.py` from the repository root to display line numbers. For an end-to-end run with fake data, use the [Mac learning lab](mac-learning-lab.md).

- Entry points — [main.py](#mainpy), [aws_handler.py](#aws_handlerpy), [api_lab.py](#api_labpy)
- Shared code — [proofpoint_client.py](#proofpoint_clientpy), [report.py](#reportpy)
- Verification — [Python tests](#python-tests)

## main.py

The local entry point converts terminal arguments into a one-row probe or an Excel report. [Read the source](../main.py).

| Lines | What the code does |
| --- | --- |
| [1](../main.py#L1) | The module docstring labels this file as the CLI entry point. |
| [3–7](../main.py#L3-L7) | `argparse` reads terminal arguments. `Sequence` describes the optional collection of argument strings. `getpass` prompts for a credential without normal terminal echo. `Path` represents filesystem paths. |
| [9–11](../main.py#L9-L11) | Imports the shared API client and workbook-writing function from this repo. |
| [14–16](../main.py#L14-L16) | `build_parser` creates and describes a parser. The return annotation tells readers and tooling what kind of object comes back. |
| [17](../main.py#L17) | A positional argument chooses `probe` or `report`. The parser rejects values outside those choices. |
| [18–19](../main.py#L18-L19) | Requires the ZenGuide tenant region and limits it to the five region codes shown. |
| [20](../main.py#L20) | Requires a campaign name. Quote a name with spaces in Terminal so the shell treats it as one argument. |
| [21–23](../main.py#L21-L23) | Creates an optional output switch, converts its value to a `Path`, sets the default workbook path, and returns the parser. |
| [26–28](../main.py#L26-L28) | `run` takes explicit arguments for tests or uses the process arguments when the parameter is `None`. Parsed switches become attributes on `args`. |
| [29–31](../main.py#L29-L31) | Prompts for the Results API JWT and builds the shared client with that token and the selected tenant region. |
| [32–37](../main.py#L32-L37) | For a probe, requests a page size of one, prints the number of returned rows and whether the next-page marker is truthy, and returns success code `0`. |
| [38–41](../main.py#L38-L41) | For the report command, writes the workbook, prints the returned path, and returns success. Exceptions leave this path before it prints success. |
| [44–46](../main.py#L44-L46) | When Python runs this file directly, the entry-point guard calls `run` and uses its integer result as the process exit code. Importing the module leaves the application idle. |

## aws_handler.py

Lambda calls `aws_handler.lambda_handler` with a JSON event and invocation context. Terraform wires its configuration, and the Python code makes the reporting calls. [Read the source](../aws_handler.py).

| Lines | What the code does |
| --- | --- |
| [1](../aws_handler.py#L1) | Describes this module as the Lambda adapter. |
| [3–8](../aws_handler.py#L3-L8) | Loads JSON parsing, the environment mapping, a mapping type annotation, filesystem paths, and temporary-directory cleanup from Python's standard library. |
| [10–11](../aws_handler.py#L10-L11) | Imports the AWS SDK. |
| [13–15](../aws_handler.py#L13-L15) | Reuses the local CLI's API client and report builder. |
| [18–23](../aws_handler.py#L18-L23) | A private helper reads an environment variable, uses an empty string when absent, strips whitespace, raises an error naming a missing setting, and returns the value otherwise. |
| [26–28](../aws_handler.py#L26-L28) | Starts the secret reader and calls Secrets Manager's `GetSecretValue` using the configured secret ID. AWS SDK failures propagate. |
| [29–34](../aws_handler.py#L29-L34) | Parses `SecretString` as JSON and extracts `jwt`. Missing keys, unexpected container types, or invalid JSON all become a consistent error. `from None` suppresses the original exception context in the displayed traceback. |
| [35–38](../aws_handler.py#L35-L38) | Requires a nonblank string and returns its trimmed value. The vendor endpoint performs authentication when the client sends it. |
| [41–42](../aws_handler.py#L41-L42) | Defines the function Lambda invokes and documents its expected job. The annotation describes the mapping it returns on success. |
| [43–47](../aws_handler.py#L43-L47) | Reads `campaign_name` from a dictionary, trims it when it is a string, and rejects missing or blank names before calling AWS. |
| [49–53](../aws_handler.py#L49-L53) | Reads the secret reference, ZenGuide region, destination bucket, and S3 encryption key reference. The JWT itself is retrieved separately at runtime. |
| [54–57](../aws_handler.py#L54-L57) | Gets the AWS invocation ID from context and checks that it is a nonblank string. |
| [59–61](../aws_handler.py#L59-L61) | Creates the API client using the fetched JWT and builds an object key under `proofpoint-reports/` from the invocation ID. A new invocation can create a new object. |
| [62–66](../aws_handler.py#L62-L66) | Creates temporary space under Lambda's `/tmp`, runs the report writer there, and opens the result in binary-read mode. The nested context managers close the file and clean the directory. |
| [67–70](../aws_handler.py#L67-L70) | Requests an S3 upload to the configured bucket and object key using the open workbook stream. |
| [71–75](../aws_handler.py#L71-L75) | Labels the file as an XLSX workbook and requests server-side KMS encryption with the configured key. |
| [76–77](../aws_handler.py#L76-L77) | Returns the successful status and object location to the caller. |

## api_lab.py

This standalone practice client uses a public HTTP echo service and synthetic request values. It gives you a small example to understand before the vendor API. [Read the source](../api_lab.py).

| Lines | What the code does |
| --- | --- |
| [1](../api_lab.py#L1) | States that this is an HTTP exercise with synthetic data. |
| [3–7](../api_lab.py#L3-L7) | Imports `sys` for the command-line flags and `requests` for HTTP. |
| [9–12](../api_lab.py#L9-L12) | Sets the endpoint, a dictionary containing the practice campaign and numbered page, and the JSON response preference. |
| [15–18](../api_lab.py#L15-L18) | Defines `run` with sending off by default, prepares a GET request, and prints the method and encoded URL. Preparing the request is local. |
| [19–21](../api_lab.py#L19-L21) | Returns early in preview mode. |
| [22–24](../api_lab.py#L22-L24) | Sends the practice GET when enabled, using connect and read timeouts, then prints the HTTP status code. |
| [25–27](../api_lab.py#L25-L27) | Checks for an HTTP error, decodes the JSON, and prints the parameters echoed in the `args` field. |
| [30–32](../api_lab.py#L30-L32) | When run directly, checks for `--send` in the command-line arguments and passes the resulting Boolean to `run`. |

## proofpoint_client.py

One client instance represents one regional ZenGuide tenant. `fetch_page` makes a request and `iter_events` streams rows across pages. [Read the source](../proofpoint_client.py).

| Lines | What the code does |
| --- | --- |
| [1](../proofpoint_client.py#L1) | Identifies the vendor and purpose of the client. |
| [3–6](../proofpoint_client.py#L3-L6) | Imports JSON encoding, collection interfaces for annotations, and helpers that define the client record and its fields. |
| [8](../proofpoint_client.py#L8) | Imports the HTTP library. |
| [10–17](../proofpoint_client.py#L10-L17) | Maps each of the US, EU, AP, CA, and IN tenant codes to the exact host configured in the starter. The mapping restricts which host can receive the bearer credential. |
| [20–27](../proofpoint_client.py#L20-L27) | Declares a dataclass with a generated constructor, frozen fields, and fixed attribute slots. It stores the region and JWT. `repr=False` keeps the JWT out of the generated object representation. |
| [29–32](../proofpoint_client.py#L29-L32) | The generated constructor calls `__post_init__`. It trims both strings, uppercases the region, and maps wrong input types to empty strings for validation. |
| [33–37](../proofpoint_client.py#L33-L37) | Rejects unsupported regions and empty or whitespace-containing tokens. Paste the raw JWT without the `Bearer` prefix. |
| [38–40](../proofpoint_client.py#L38-L40) | Uses `object.__setattr__` inside setup to store the validated values on the otherwise frozen object. |
| [42–45](../proofpoint_client.py#L42-L45) | The property assembles the HTTPS URL from the regional host and `/api/reporting/phishing`. Callers read `client.url` like an attribute. |
| [47–52](../proofpoint_client.py#L47-L52) | `fetch_page` defaults to page 1 with up to 100 rows, normalizes a campaign string, and rejects an empty name before making a request. |
| [53–57](../proofpoint_client.py#L53-L57) | Validates a positive integer page number and a page size from 1 through 100. It explicitly rejects Boolean values because Python treats `bool` as a subclass of `int`. |
| [59–60](../proofpoint_client.py#L59-L60) | Builds the authorization and response preference headers. |
| [61–67](../proofpoint_client.py#L61-L67) | Serializes a one-element campaign-name list to JSON for the filter, requests inclusion of no-action rows, and supplies the page number and size as query parameters. These are the starter's requested API fields. |
| [68–76](../proofpoint_client.py#L68-L76) | Sends a GET to the configured host with those headers and parameters. The timeout pair covers connecting and waiting for data. Redirect following is disabled. |
| [77–79](../proofpoint_client.py#L77-L79) | Converts request-library failures into a general connection error and suppresses the original traceback context. |
| [81–83](../proofpoint_client.py#L81-L83) | Rejects statuses other than HTTP 200 and identifies the status and page number for troubleshooting. |
| [84–88](../proofpoint_client.py#L84-L88) | Parses the response body as JSON and reports a readable error if decoding fails. |
| [89–95](../proofpoint_client.py#L89-L95) | Requires a dictionary response with a `data` list and a `links` dictionary, then returns the page. Row-level validation belongs to `report.py`. |
| [97–101](../proofpoint_client.py#L97-L101) | Declares a generator yielding mapping-like rows, with a default safety cap of 100 pages. Rejects a nonpositive, Boolean, or noninteger cap. The function starts executing when a caller consumes the generator. |
| [102–106](../proofpoint_client.py#L102-L106) | Counts from page 1 through the cap, fetches each page, gets its rows, and interprets `links.next` as a Boolean. It uses the marker to decide whether to increment the page number. |
| [107–109](../proofpoint_client.py#L107-L109) | Stops with an error if an empty page claims another page exists. |
| [110–113](../proofpoint_client.py#L110-L113) | `yield from` gives the caller each row on this page. If there is no next marker, returning ends iteration successfully. |
| [114–115](../proofpoint_client.py#L114-L115) | If the loop exhausts the cap while more pages remain, raises an error. This distinction keeps a partial pull from looking complete. |

## report.py

Transforms rows into immutable, campaign-level counts and writes an Excel sheet. The workbook starts after the report finishes consuming and validating the API results. [Read the source](../report.py).

| Lines | What the code does |
| --- | --- |
| [1](../report.py#L1) | Describes validation, aggregation, and workbook generation. |
| [3–7](../report.py#L3-L7) | Loads collection interfaces, the dataclass decorator, `reduce` to fold input rows into a running result, and the filesystem path type. |
| [9–10](../report.py#L9-L10) | Imports XlsxWriter to produce XLSX files. |
| [13–19](../report.py#L13-L19) | Defines a frozen, slotted metric record with one event label and three integers. The integers count rows, distinct identifiable users, and unidentified rows. |
| [22–27](../report.py#L22-L27) | Defines a frozen, slotted summary containing the normalized campaign name, one GUID, and a tuple of event-type metrics. |
| [30–31](../report.py#L30-L31) | Names a four-part accumulator type. It holds IDs, row counts by event label, unique identifiable-user sets by label, and unidentified counts by label. |
| [34–36](../report.py#L34-L36) | A private function takes one row and the current accumulator, then unpacks all four parts into named variables. |
| [37–40](../report.py#L37-L40) | Checks that the incoming row and its `attributes` value behave like dictionaries. An absent or malformed attributes object raises an error. |
| [41–43](../report.py#L41-L43) | Rejects a row whose campaign name differs from the requested campaign. |
| [45–49](../report.py#L45-L49) | Reads and trims the `campaign_guid` field. Missing, non-string, and blank IDs fail validation. |
| [50–53](../report.py#L50-L53) | Adds the ID to a fresh set with the union operator. Two distinct IDs mean that the name matched more than one campaign. |
| [55–60](../report.py#L55-L60) | Reads and trims the event label, uses `Unknown` for a missing or blank label, and creates an updated mapping with that label's event-row count raised by one. |
| [62–68](../report.py#L62-L68) | Normalizes a string identifier by trimming and case-folding it. When it contains a non-asterisk character, adds it to the label's set and returns the updated tuple. Adding an existing identifier again preserves the unique count. |
| [69–75](../report.py#L69-L75) | For a blank, missing, non-string, or all-asterisk identifier, keeps the unique set intact and returns a new mapping with that label's unidentified-row count raised by one. |
| [78–83](../report.py#L78-L83) | `summarize_events` accepts any iterable of rows, including the client's generator, then normalizes and validates the campaign input. |
| [84–90](../report.py#L84-L90) | Starts with one empty set and three empty mappings. `reduce` calls the anonymous function for every row in order. That function applies `_add_event` with the campaign captured from the enclosing function. The final tuple is unpacked into four values. |
| [91–93](../report.py#L91-L93) | Rejects zero returned rows, so the caller receives an explicit failure for an empty dataset. |
| [94–103](../report.py#L94-L103) | Builds one `EventMetric` per sorted event label. It takes the row count directly, counts members of the unique-user set, and defaults the unidentified count to zero when absent. The outer `tuple` collects the records into an immutable sequence. |
| [104–105](../report.py#L104-L105) | Returns the campaign summary and obtains its single validated GUID from the set. |
| [108–114](../report.py#L108-L114) | `write_report` consumes all rows into a summary, converts the destination to a `Path`, and creates missing parent directories. A pagination or validation exception occurs before this code opens the workbook. |
| [115–121](../report.py#L115-L121) | Opens the workbook within a context manager that closes it on exit, creates the summary sheet, sets column widths, and defines a bold blue header style. |
| [122–126](../report.py#L122-L126) | Writes the campaign label and actual name in A1/B1, then the GUID label and value in A2/B2. API-provided text is written as text. |
| [127–138](../report.py#L127-L138) | Writes four column headings starting at A4. The library counts from zero, so row index 3 is the fourth spreadsheet row. |
| [139–144](../report.py#L139-L144) | Starts the metric loop at zero-based row 4 and writes the event label followed by three numeric counts in matching columns. |
| [145–147](../report.py#L145-L147) | Freezes the first four spreadsheet rows, closes the workbook when leaving the context, and returns the destination path. |

## Python tests

In these files, `unittest.TestCase` provides assertions and test discovery. `Mock` is a programmable stand-in that records calls. `patch` swaps the named dependency temporarily. With stacked decorators, the bottom-most patch supplies the first mock argument after `self`. An `if __name__ == "__main__"` guard starts the test runner when the file is executed directly. From the repo root, run `python -m unittest discover -s tests -v` after activating the virtual environment.

### test_api_lab.py

Verifies both modes of the HTTP learning command. [Read the test file](../tests/test_api_lab.py).

| Lines | What the code does |
| --- | --- |
| [1–5](../tests/test_api_lab.py#L1-L5) | Imports the standard test runner, test doubles, and module under test. |
| [8–16](../tests/test_api_lab.py#L8-L16) | Defines a discoverable test class, replaces printing and the outgoing GET, calls preview mode, verifies zero GET calls, and checks that the second printed argument contains the encoded campaign. |
| [18–25](../tests/test_api_lab.py#L18-L25) | Patches the same two boundaries for send mode. Configures a fake HTTP 200 response and the JSON returned by the practice server. |
| [27–32](../tests/test_api_lab.py#L27-L32) | Executes the send branch, checks that it calls the response's HTTP error check once, and verifies it prints the status. |
| [35–37](../tests/test_api_lab.py#L35-L37) | Runs this file's tests when executed directly. |

### test_aws_handler.py

Verifies the Lambda event, environment, secret, and upload contracts with test doubles for AWS. [Read the test file](../tests/test_aws_handler.py).

| Lines | What the code does |
| --- | --- |
| [1–8](../tests/test_aws_handler.py#L1-L8) | Imports JSON for the fake secret, the environment mapping, test APIs, `SimpleNamespace` for an object with an invocation-ID attribute, and the Lambda handler. |
| [11–17](../tests/test_aws_handler.py#L11-L17) | Defines the suite and iterates over three bad campaign payloads. Each `subTest` labels one case. `assertRaisesRegex` checks the exception type and message. |
| [19–30](../tests/test_aws_handler.py#L19-L30) | Temporarily replaces the environment with four fake configuration values. `clear=True` isolates the test from the real environment and patching restores it after the test. |
| [31–35](../tests/test_aws_handler.py#L31-L35) | Replaces workbook generation, client construction, and the AWS SDK client factory with mocks passed into the test method. |
| [36–40](../tests/test_aws_handler.py#L36-L40) | Creates two mocks, gives Secrets Manager a fake JSON token response, and routes client requests by service name to either the secrets or storage mock. |
| [42–45](../tests/test_aws_handler.py#L42-L45) | Defines a stub report writer that puts placeholder bytes at the path passed by the handler and returns the path. That lets the handler exercise real file opening. |
| [47–49](../tests/test_aws_handler.py#L47-L49) | Routes the report mock to the stub and invokes the handler with the fake event and context. |
| [51–53](../tests/test_aws_handler.py#L51-L53) | Checks the client received the expected region and token, then reads the named arguments passed to S3. |
| [54–58](../tests/test_aws_handler.py#L54-L58) | Checks the bucket, request-specific key, encryption mode, KMS key, and success status. These assertions check the request the SDK would receive. |
| [60–71](../tests/test_aws_handler.py#L60-L71) | Recreates the isolated fake environment and replaces the AWS client factory for the failure case. |
| [72–75](../tests/test_aws_handler.py#L72-L75) | Returns a JSON object without a `jwt` field, then checks that calling the handler raises the expected validation error. |
| [78–80](../tests/test_aws_handler.py#L78-L80) | Starts the test runner if invoked directly. |

### test_end_to_end.py

Runs the real CLI, client, and Excel writer together while mocking the prompt and HTTP. [Read the test file](../tests/test_end_to_end.py).

| Lines | What the code does |
| --- | --- |
| [1–7](../tests/test_end_to_end.py#L1-L7) | Imports temporary workspace tools, test assertions and mocks, and the CLI module. |
| [10–14](../tests/test_end_to_end.py#L10-L14) | Defines the suite and replaces the credential prompt and outbound HTTP call. The prompt mock supplies a dummy token. |
| [15–17](../tests/test_end_to_end.py#L15-L17) | Creates an HTTP response double with success status 200. |
| [18–31](../tests/test_end_to_end.py#L18-L31) | Builds a JSON-decoded fixture with one synthetic row, one click label, one participant, and no next page. The patched GET returns the configured response. |
| [33–47](../tests/test_end_to_end.py#L33-L47) | Creates an automatically cleaned directory, forms the output path, and passes ordinary report command arguments to `main.run`. |
| [49–52](../tests/test_end_to_end.py#L49-L52) | Checks for exit code 0, the ZIP signature used by XLSX files, and the actual first-page query argument. |
| [55–57](../tests/test_end_to_end.py#L55-L57) | Starts this file's test runner when executed directly. |

### test_main.py

Verifies the two CLI branches in isolation. [Read the test file](../tests/test_main.py).

| Lines | What the code does |
| --- | --- |
| [1–6](../tests/test_main.py#L1-L6) | Imports the test runner, filesystem path type, patching, and the CLI module. |
| [9–14](../tests/test_main.py#L9-L14) | Declares the test class, replaces credential input, client construction, and printing, and defines the probe test. |
| [15–19](../tests/test_main.py#L15-L19) | Gives the probe a one-row fake result with a next-page marker, runs the command, and checks the successful exit and printed row count. |
| [21–25](../tests/test_main.py#L21-L25) | Patches the credential prompt and client again, plus the report writer, which returns a canned destination path. |
| [26–29](../tests/test_main.py#L26-L29) | Runs report mode and checks that the CLI returns success and calls the writer once with the created client, campaign, and parsed `Path`. |
| [32–34](../tests/test_main.py#L32-L34) | Starts test discovery for direct execution. |

### test_proofpoint_client.py

Checks input validation, outbound request arguments, bad responses, pagination, and the safety cap. [Read the test file](../tests/test_proofpoint_client.py).

| Lines | What the code does |
| --- | --- |
| [1–7](../tests/test_proofpoint_client.py#L1-L7) | Imports testing and mocking tools, `requests` for a simulated timeout exception, and the API client. |
| [10–15](../tests/test_proofpoint_client.py#L10-L15) | Defines a response factory. Each call creates a fresh mock, sets its HTTP status, configures what `json()` returns, and gives the mock back. |
| [18–24](../tests/test_proofpoint_client.py#L18-L24) | Defines the suite and verifies unsupported regions and the accidental `Bearer` prefix produce the intended validation errors. |
| [26–32](../tests/test_proofpoint_client.py#L26-L32) | Uses a configured client and four named subcases to check blank campaigns, page zero, and page sizes below and above the allowed range. |
| [34–40](../tests/test_proofpoint_client.py#L34-L40) | Replaces the outbound GET, gives it a valid empty page, and requests one row with padded region and campaign inputs to exercise normalization. |
| [42–51](../tests/test_proofpoint_client.py#L42-L51) | Checks the empty page, outbound URL, bearer header, serialized campaign filter, no-action flag, page size, timeouts, and disabled redirects. |
| [53–58](../tests/test_proofpoint_client.py#L53-L58) | Makes the GET raise a simulated timeout, checks the public error message, and verifies the underlying exception text is absent from that message. |
| [60–66](../tests/test_proofpoint_client.py#L60-L66) | Patches the GET for a set of failure checks and confirms an HTTP 429 becomes a readable runtime error. |
| [68–72](../tests/test_proofpoint_client.py#L68-L72) | Returns HTTP 200 but makes JSON decoding fail, then checks the invalid-JSON error. |
| [74–78](../tests/test_proofpoint_client.py#L74-L78) | Tries non-dictionary payload, non-list rows, and non-dictionary links. All must fail the same structural contract. |
| [80–86](../tests/test_proofpoint_client.py#L80-L86) | Supplies an ordered sequence of two fake responses. The first advertises page two and the second ends the listing. |
| [88–92](../tests/test_proofpoint_client.py#L88-L92) | Converts the generator to a list to consume it, then checks both row IDs and both outgoing page numbers in order. |
| [94–99](../tests/test_proofpoint_client.py#L94-L99) | Returns an empty page with a next marker and checks that iteration raises the empty-page error. |
| [101–104](../tests/test_proofpoint_client.py#L101-L104) | Returns one page that advertises more results, then sets the cap to one and checks the limit failure. |
| [106–107](../tests/test_proofpoint_client.py#L106-L107) | Consumes an iterator with an invalid zero cap to trigger and check input validation. |
| [110–112](../tests/test_proofpoint_client.py#L110-L112) | Starts the tests for direct execution. |

### test_report.py

Checks aggregation, ambiguous campaign IDs, workbook output, and failure before publication. [Read the test file](../tests/test_report.py).

| Lines | What the code does |
| --- | --- |
| [1–8](../tests/test_report.py#L1-L8) | Imports temporary file tools, the test framework, path support, report functions, and sets the common practice campaign name. |
| [11–25](../tests/test_report.py#L11-L25) | A fixture helper gives each argument a synthetic default and returns a dictionary with the same nested attributes shape the report expects. Explicit arguments can model missing users or bad campaign IDs. |
| [28–34](../tests/test_report.py#L28-L34) | `FakeClient` stores supplied rows in a tuple and yields them through the same `iter_events` method used by production code. This version has no network dependency. |
| [37–50](../tests/test_report.py#L37-L50) | Defines the suite and summarizes a set of practice rows with a repeated identifier in different casing, a second user, a masked user, and an unknown event with missing identity. |
| [52–57](../tests/test_report.py#L52-L57) | Checks the GUID, finds the metric record for each event type via generator expressions, and compares the exact triples of rows, identifiable users, and unidentified rows. |
| [59–67](../tests/test_report.py#L59-L67) | Defines failure fixtures for empty data, missing attributes, wrong campaign name, missing GUID, and two GUIDs for one name. |
| [68–71](../tests/test_report.py#L68-L71) | Iterates through each fixture and checks the associated `ValueError` with an individually named subtest. |
| [73–77](../tests/test_report.py#L73-L77) | Writes a report from a fake client into a nested path inside a temporary directory. |
| [79–82](../tests/test_report.py#L79-L82) | Checks that the writer returns the path, creates the file, and produces the leading bytes of a ZIP container. |
| [84–89](../tests/test_report.py#L84-L89) | Defines a broken client whose generator yields one row and raises on the next iteration, simulating a later page failure. |
| [91–96](../tests/test_report.py#L91-L96) | Calls the writer with a fresh path and checks that the error propagates and the output file was never created. |
| [99–101](../tests/test_report.py#L99-L101) | Runs the tests when the file is executed directly. |

## Check that you can trace one job

1. Start with the event or CLI flags and name the line that establishes the campaign.
2. Find where the JWT becomes an authorization header and where the output bucket receives only the workbook.
3. Explain how `links.next` changes the client loop and why a page-two error leaves the report writer without a completed summary.
4. Follow the duplicate and masked-user test through the report accumulator, and predict the three worksheet counts before running the test.
