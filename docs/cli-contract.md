# CLI contract 1.1

Status: implementation specification, ratified 2026-09-20 for issue #1. The executable implements configuration/auth and the dedicated accounting commands in the
[resource guide](resources.md). The [constitution](../.specify/memory/constitution.md)
governs enforcement.
The [endpoint matrix](api/endpoint-matrix.md) records the implemented dedicated API operations.

## Commands and input

Use `dinero <resource> <verb> [path-arguments] [options]`. Commands are discoverable through
`--help` at every level. Path values are positional except organization context, which is
selected through `--organization ID` or saved configuration. Organizations list and local
config/auth operations do not require a selected organization. Missing context fails before
an API request. No fuzzy organization selection or automatic selection of the first account.

The read-only command `manual-vouchers get GUID` takes the manual voucher UUID and returns
the complete voucher, including its lines and any additional response fields.

Setting precedence is: explicit command option > corresponding `DINERO_*` environment
variable > saved config > built-in default. Unset values do not override lower layers; an
explicit empty/invalid value is an error, not a fallback. For organization this is
`--organization` > `DINERO_ORGANIZATION` > saved `organization`; there is no built-in default.
`--json` selects JSON regardless of environment/saved output preference. Reads expose resolved
non-secret configuration; config writes change only the named saved field, never persist the
environment as a side effect. Trust allowlists are an exception: only explicit saved config
changes can extend them, never an environment override.

Query options preserve Dinero names on the wire. JSON keys and response field casing remain
unchanged. Domain terms such as ContactGuid, Voucher, Entry and Invoice are not translated.
CLI names use lower-case kebab-case. No local accounting/tax/payment business logic is added.

Every data command accepts `--json` on that command, including local auth/config status.
Options are supplied on the command that owns them; root-level `--json` is not promised.
`--help` and `--version` are control output and do not require credentials or network.
No normal command requires a TUI or confirmation prompt. A mutating verb is an explicit
operation; human/agent authorization must cover it. Help identifies create/update/delete,
book/send and raw post/put/delete as changes. Do not silently book or send a draft.

### JSON request payloads

`--input FILE` reads UTF-8 JSON, and `--input -` reads stdin. A request payload must be a JSON
object. Reject invalid UTF-8, invalid JSON, duplicate object keys and non-finite numbers before
network activity. Preserve unknown fields so new API fields do not require a CLI release;
validate known structural requirements without reproducing Dinero business rules.

Convenience body options include only explicitly supplied values; option defaults do not
materialize into request fields. Combine input and options at the top level only. If an
explicit option names a key already in the JSON object, fail with input exit code 2, even
if the values are equal. There is no implicit override or recursive merge. Nested objects
and line arrays are provided as JSON. No automatic GET/merge/PUT occurs for an update.

Version-sensitive writes use the exact Timestamp obtained by a prior explicit read. Keep it
as an opaque string. Never auto-fetch or refresh a timestamp during a write, and never retry
a conflicting or ambiguous mutation. Dinero determines which drafts/states can be changed.

## Output and errors

Human mode renders compact tables or labelled details. Empty lists report no results, empty
successful bodies report completion, and non-TTY output remains readable. Merely indenting
JSON is not human mode. Do not truncate data without an explicit indication in human mode.

JSON success is exactly one JSON document and a newline on stdout, exit 0, with the API
response shape preserved: arrays remain arrays, objects remain objects and scalars remain
scalars. An empty successful HTTP body (including 204) is represented as JSON `null`.
No status envelope, progress, ANSI escapes or informational messages share stdout.
Local commands return documented non-secret objects, rather than claiming an API response.

Errors leave stdout empty. Human diagnostics go to stderr. With `--json`, stderr contains
exactly one object and a newline:

```json
{"error": true, "status": 400, "message": "API error description", "details": {}}
```

`status` is the HTTP status when there was an HTTP response; otherwise it is null. `message`
is a useful non-secret diagnostic; `details` preserves safe structured API error information
(or is an empty object for local errors). JSON parser/argument/config/auth/transport failures
follow this contract too, including missing arguments and unknown options when `--json` was
supplied. A broken output pipe exits quietly with a nonzero transport/output code.

| Exit | Meaning |
| --- | --- |
| 0 | Success, including help/version |
| 1 | Unexpected internal failure; sanitized diagnostic, no traceback or secrets |
| 2 | Arguments, JSON input or configuration invalid/missing |
| 3 | Missing/expired authorization, token grant failure, or API HTTP 401 |
| 4 | API HTTP failure other than 401/429; includes 403 and conflicts |
| 5 | Transport, unsupported response format, or output I/O failure |
| 6 | HTTP 429 rate limit |
| 130 | User interruption |

Never print credentials, authorization codes, client secrets or access/refresh tokens in
success, error, config, debug output or logs. Redact known secret values and sensitive fields
before rendering remote error data; this security rule takes precedence over error-detail
fidelity. Successful accounting data otherwise remains unmodified. Do not echo an invalid
secret argument or dump a raw OAuth response. Secrets are never required as CLI arguments.

## Deterministic HTTP and escape hatch

The escape hatch is for manual use. Agents must use dedicated commands under API-001 in the
constitution, and report missing capabilities rather than reconstructing API requests.

`dinero api get|post|put|delete PATH` uses the same auth, config, organization resolution,
HTTP client and output boundary as dedicated commands. It accepts `--json`, `--organization`,
`--query KEY=VALUE` repeatedly and `--input FILE|-` on body-capable methods. Split a query
pair at the first equals sign; preserve duplicates/order and URL-encode keys/values exactly
once. GET has no `--input`. The method is explicit and mutation help is labelled accordingly.

PATH is an API-root-relative path beginning with `/`, optionally containing the exact
`{organizationId}` placeholder. Replace only that placeholder with an encoded selected
organization. A fully specified path is unchanged; organization override affects only a
placeholder. Reject unsupported placeholders, absolute/network-path URLs, fragments,
embedded credentials, backslashes and traversal. Supply query parameters through --query,
not an embedded query string. No arbitrary auth/header override is offered.

Default origin is `https://api.dinero.dk`. Base URLs and trusted origins require HTTPS with
a hostname and valid port, no userinfo, query or fragment; the base is an origin (no path
prefix). TLS certificate verification is always enabled. The saved trusted-origin allowlist
initially contains only `https://api.dinero.dk:443`. A different origin requires an explicit
saved allowlist addition before any authenticated request; changing the base URL or its
environment override alone never authorizes bearer forwarding. Normalize scheme/hostname
and effective port for comparison. Record the authorized API origin with tokens; changing
it requires new authorization, rather than forwarding an existing token to the new host.
Reject origins outside the allowlist before token refresh or request construction.
Follow no redirects with credentials. Use explicit timeouts. One
command sends one API operation, apart from necessary token refresh. Initially no automatic
HTTP retries, including on 429, are performed: return exit 6 and safely expose Retry-After
when present. Any future bounded retry policy must be explicit and must not replay writes.
A timeout/disconnection after a mutation is an uncertain result: inspect server state before
repeating it. Do not report a failed local token save as a successful login/refresh.

The initial escape hatch supports JSON requests and JSON or empty responses only. Invalid
JSON/non-JSON success fails clearly with exit 5; it is not wrapped as fake JSON success.
Multipart/file upload and custom headers require an explicit future extension.
The dedicated `files download FILE_GUID --output PATH` command is the binary extension in 1.1;
the manual escape hatch remains JSON-only. Download returns local `{path, bytes}` metadata on
stdout, saves original bytes to a new file, refuses stdout destinations and existing targets,
and atomically publishes a private sibling temporary file with no-clobber hard linking.
The parent must exist and its filesystem must support hard links; no copy fallback is provided.
Handled failures/interruption clean temporary files; forced termination can leave them behind.
All shared authentication, organization, HTTP-error and no-retry rules still apply.

## Shared implementation boundaries

Commands assemble arguments and call services; they do not own token storage or HTTP sessions.
Config provides typed, non-secret settings and deterministic option/environment/file precedence.
Auth owns browser/redirect flow, token exchange and process-safe token rotation through a secret
store. The async HTTP client owns origin validation, authenticated requests, status translation
and timeouts. Output owns human rendering, JSON serialization and sanitized common errors.
Tests replace network/auth boundaries and run the actual CLI parser and command callbacks.

Keep commands within these shared boundaries.
Credentials and live Dinero consent are external prerequisites for opt-in live tests, not CI.
Live bookkeeping is never part of automated tests or initial setup.

## Sources and change policy

- [Dinero OpenAPI](https://api.dinero.dk/openapi/v1/swagger.json), fetched 2026-09-20;
  source checksum is recorded with the endpoint extraction.
- [Dinero authorization](https://developer.dinero.dk/documentation/authorization/): Visma
  user authorization, form-post callback, URL-encoded token exchange and offline_access.
- [Constitution](../.specify/memory/constitution.md): output, safety and governance requirements.

Exit codes, payload collision policy, command names and chosen endpoint versions are CLI
contract decisions. Review changes in a PR, update this version and the command-contract tests;
do not silently reinterpret established scripting behavior.

## Implemented output boundary

The executable uses UTF-8 for stdout/stderr, including redirected Windows output. Each JSON
result is serialized completely before it is written; unsupported values cannot produce a
partial JSON document. Terminal presentation escapes control characters in values, keys and
remote error messages. Human API errors show HTTP status and safe details on stderr.

Parser errors honor a valid environment/saved output preference as well as `--json`. If the
configuration cannot be read or validated, its output preference cannot be used; the error is
still reported, with `--json` guaranteeing a JSON envelope even for broken configuration.
Changing the saved output preference does not override an active `DINERO_OUTPUT` value.

Ctrl-C and input interruption return 130 with one safe diagnostic. Closed stdout/stderr pipes
return 5 quietly, including renderer shutdown, with no additional traceback. Unexpected internal
exceptions reach a sanitized process-level exception hook and exit 1; their values, locals and
tracebacks are never emitted by the executable. This is a failure boundary, not an alternate
success path. Direct Python-library callers retain ordinary exceptions for debugging.

The shared payload reader accepts strict UTF-8 JSON objects from a file or `--input -`, rejecting
duplicate keys, non-finite numbers, invalid Unicode and unsupported nesting before API execution.
Dedicated resource commands and the manual escape hatch use this reader. Actual subprocess tests complement
the command registry for process encoding, pipeline closure and unexpected-failure behavior.
