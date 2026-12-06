# Dedicated resource commands

`organizations list` discovers accessible organizations without saving or requiring a default.
With personal authorization, a configured organization must still match its bound credentials;
without a selected organization the read-only discovery command works normally.

```sh
dinero organizations list --json
dinero contacts list --organization 123 --page 0 --page-size 100 --json
dinero products list --organization 123 --free-text-search 'Consulting' --json
```

Contact and product lists expose `--fields`, `--query-filter`, `--changes-since`, `--page`,
`--page-size` (1–1000), and `--deleted-only` / `--no-deleted-only`. The two boolean options are
mutually exclusive. Omission sends no value and leaves the API default intact. A list request
fetches one page only, preserving the full server response and its pagination metadata.

Get/update/delete take the resource GUID as an argument. Create/update accept `--input FILE|-`
and convenience options. Input is a strict UTF-8 JSON object. Unknown fields are retained;
fields present in both input and options are rejected. Updates send the supplied full payload,
without fetching or merging the existing record.

Contacts require `Name`, `CountryKey`, `IsPerson`, `IsMember`, `UseCvr`; products require
`BaseAmountValue`, `Quantity`, `AccountNumber`, `Unit`. Use `--help` for available options.
No country, account, quantity, unit or boolean business defaults are invented.

Example contact payload (use only for an authorized creation):

```json
{"Name":"Acme A/S","CountryKey":"DK","IsPerson":false,"IsMember":false,"UseCvr":false}
```

```sh
dinero contacts create --organization 123 --input contact.json --json
dinero contacts create --organization 123 --name 'Acme A/S' --country-key DK \
  --no-is-person --no-is-member --no-use-cvr --json
```

PowerShell accepts the same one-line commands; prefer `--input contact.json` to avoid pipeline
encoding differences. Default output is human-readable; `--json` outputs one unchanged API
result. Common errors go to stderr with nonzero status. Create/update/delete mutate records;
delete has no interactive prompt, request body or automatic retry. No live mutations are needed
for command verification.

Agents must use these dedicated commands. If a required operation is not implemented, add it
through the issue/PR workflow before agent use; do not use the raw escape hatch or direct HTTP.

## Read a manual voucher

Use the manual voucher’s own UUID in place of GUID. The voucher number and the attached file ID
identify different things. The response includes all fields returned by Dinero.

```sh
dinero manual-vouchers get GUID --organization 123 --json
```

## Accounting reads

```sh
dinero entries list --organization 123 --from-date 2026-01-01 --to-date 2026-09-20 --no-include-primo --json
dinero entries changes --organization 123 --changes-from 2026-09-01T00:00:00Z --json
dinero accounts entry --organization 123 --fields AccountNumber,Name,VatCode,Category,IsHidden --json
dinero accounts purchase --organization 123 --json
dinero accounts deposit --organization 123 --fields AccountNumber,Name,IsDefault,IsHidden --json
dinero accounting-years list --organization 123 --json
dinero vat-types list --organization 123 --json
dinero files list --organization 123 --file-status Unused --page 0 --page-size 1000 --json
```

Dates for entries use ISO date/date-time syntax and are sent unchanged, including offsets.
Neither a period nor includePrimo is invented: omit it to preserve Dinero's default, or specify
`--include-primo`/`--no-include-primo`. Opposing flags fail. These entry/lookup endpoints have no
pagination or generic query filter. Only entry accounts expose `--category-filter`.

`files list` returns archive metadata and links. Filters are `--extensions`
(comma-separated), `--uploaded-before`/`--uploaded-after` (YYYY/MM/DD), and
`--file-status All|Used|Unused`. File pagination is explicit and only one page is retrieved.
An unused file can be a duplicate, invoice, receipt or unrelated attachment; its presence alone
does not prove that a separate expense remains to be booked. No read command mutates records.

## Original documents, linked drafts and similar purchases

Use a FileGuid from `files list` to inspect an expense. These commands work in Bash and PowerShell:

```sh
dinero files download FILE_ID --organization 123 --output receipt.pdf --json
dinero purchase-vouchers get-by-file FILE_ID --organization 123 --json
dinero purchase-vouchers similar --organization 123 --input purchase.json --json
```

Replace FILE_ID with the exact opaque string returned by `files list`; it need not be a UUID.
File-ID path arguments preserve case and encode accepted values as one URL segment. Empty IDs,
whitespace, controls, path/query delimiters, percent escapes, braces and dot segments are rejected
locally. Voucher and contact GUID arguments still require UUIDs.

`files download` requires a new destination file in an
existing directory. It streams the original bytes, with no PDF-only restriction or automatic
filename from the server. Choose the extension using the listed metadata. `--output -` is rejected;
stdout contains only local metadata such as `{"path":"receipt.pdf","bytes":12345}`, or a human
table. The path is the supplied path as normalized by the platform, not a Dinero response field.
Empty successful downloads produce a zero-byte file. No OCR or PDF parsing is performed.

The download uses a private sibling temporary file and atomically publishes it with a hard link.
Existing files, directories and symlinks are never overwritten, including a file created during
the request. The destination filesystem must support hard links (for example NTFS or ext4);
unsupported filesystems fail clearly without a copy fallback. Temporary files are removed on
handled errors/interruption. Forced process termination or power loss can leave a temporary file.
Bad/missing arguments or an existing destination use exit 2; local file I/O failures use exit 5.
HTTP errors, credentials, organization binding, redirects and retries follow the shared client.

`get-by-file` returns the entire API array of draft GUIDs: empty, one or several. Choose a matching
draft explicitly, then use `purchase-vouchers get GUID` to inspect it. No result does not authorize
creating a new draft. Download the original when needed to verify the draft's contents.

`similar` takes `PurchaseVoucherCreateModelV2` through `--input FILE` or `--input -`, requiring
`PurchaseType`. For example, a UTF-8 input file can contain:

```json
{"PurchaseType":"cash","Lines":[{"Amount":125,"Description":"Office supplies"}]}
```

Supply values from the actual receipt. Unknown fields and omitted optional fields are preserved.
The command performs one POST lookup and returns Dinero's response unchanged, including
`SimilarFound`, `SimilarGuid` and `VoucherNumber`. It does not create or book anything, and does
not claim access to the Assistant's AI accounting suggestions. The shared conservative POST
transport diagnostic and zero-retry policy still apply.

Read `accounts purchase` and `vat-types list` when preparing an explicitly authorized draft.
Use existing `purchase-vouchers create/update/book` separately, with current Timestamp where
required. Finding or downloading a receipt never automatically books it or registers payment.

## Invoices and purchase vouchers

Invoice list/get/create/update/delete/book/send and `purchase-vouchers get/create/update/delete/book`
are explicit commands. There is no `purchase-vouchers list` endpoint in the verified specification.
Invoice update uses v1.2; purchase create uses v1.2, update v1.1 and get/book/delete v1.
`send` uses the invoice email endpoint, not EAN. Create only creates a draft.

For an authorized change, first get the current voucher, then provide its opaque Timestamp through
JSON or `--timestamp`. The CLI never reads/merges state during a write or automatically refreshes
an outdated timestamp. A failed or uncertain write is not retried. Book changes accounting state;
send delivers an email; delete is destructive. All execute without interactive prompts.

Invoice create requires `ProductLines`; invoice update also requires `Timestamp`. Each line
requires `AccountNumber`, `BaseAmountValue`, `Discount`, `Quantity`. Other documented fields are
optional or conditional on the provider. Example draft payload:

```json
{"ProductLines":[{"AccountNumber":1000,"BaseAmountValue":120,"Discount":0,"Quantity":1,"Unit":"hours","Description":"Consulting"}]}
```

Purchase create requires `PurchaseType`; update requires `ContactGuid`, `Lines`, `PurchaseType`,
`Timestamp`, `VoucherDate`. Each supplied line requires `Amount`. Dinero validates conditional
accounting rules, such as cash versus credit requirements; the CLI does not fill business defaults.

Book requires `Timestamp`, with optional `Number`. Delete accepts a Timestamp object. Email send
requires explicit `ShouldAddTrustPilotEmailAsBcc`, provided in JSON or through the positive/negative
flags shown in help. Receiver, subject, message and Timestamp also have options. API email defaults
are left to Dinero; inspect recipient and message before an authorized send.

All writes support `--input FILE|-` and supported top-level options, reject duplicate input/option
keys, validate structural field types and preserve unknown fields. Use file input in PowerShell.

```sh
dinero invoices list --organization 123 --status-filter Draft --page 0 --page-size 100 --json
dinero invoices get GUID --organization 123 --json
dinero purchase-vouchers get GUID --organization 123 --json
```

After explicit authorization and payload review, `invoices create --input invoice.json` creates the
draft. Booking, sending and deleting require separate authorized commands; creating a draft does
not authorize those subsequent actions. No live write is needed for testing these commands.

## Shell pipelines and exit status

In Bash, retain the CLI status before processing output:

```sh
if dinero contacts list --organization 123 --page 0 --page-size 100 --json > contacts.json; then
  jq . contacts.json
else
  exit "$?"
fi
```

PowerShell uses the same command/options. Capture the native status before `ConvertFrom-Json`:

```powershell
$result = dinero contacts list --organization 123 --page 0 --page-size 100 --json
$cliExit = $LASTEXITCODE
if ($cliExit -ne 0) { exit $cliExit }
$result | ConvertFrom-Json
```

For authorized writes use `--input contact.json` in either shell. Files must be UTF-8; in
Windows PowerShell 5.1 its default file encoding is unsuitable, so create the JSON in a UTF-8
editor or explicitly select UTF-8 without a BOM. Piped input also must be UTF-8. Do not combine
stderr with stdout before parsing JSON. The examples read only one page; inspect the original
response metadata and request subsequent pages explicitly when needed.
