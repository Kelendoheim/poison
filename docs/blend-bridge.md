# Firefox blend bridge: contract and limits

## Delivery boundary
Milestone 4a is a read-only native host, not the blend executor. It is exercised
as a real subprocess over Firefox's framing protocol. No extension is installed,
no browser profile is inspected, no pages are opened, no HTTP listener is bound,
and no networking is performed by this bridge. Milestone 4 stays incomplete.

`poison-native` is a separate executable from the human-facing Rich/Typer CLI:
stdout contains only framed UTF-8 JSON, never banners or logs. Firefox invokes
it with its manifest path and add-on ID. Only the exact fixed add-on ID
`poison@helpful-hal.local` is accepted. The browser's native manifest must also
restrict `allowed_extensions` to that ID. This is not protection against another
process running as the same OS user, which can already read Poison's files.

`poison native-manifest` emits a proposed manifest as JSON, using the installed
absolute executable path; it writes no registration file. Browser registration,
permissions, real-profile access and install/uninstall flows belong to 4b and
require an explicit user action. Windows host launching remains unimplemented
in 4a and must fail explicitly, not generate an unusable registration.

## Protocol v1
Each message is a four-byte unsigned native-endian length followed by UTF-8
JSON. Poison imposes a stricter 64 KiB limit in both directions, before reading
an incoming payload. Reject truncated frames, malformed UTF-8/JSON, non-object
messages, duplicate keys and non-finite numbers. Broken framing closes the port;
validly framed but invalid requests get a bounded error and the port continues.
EOF between frames exits normally. Writes handle partial output and flush.

Request envelope (extra fields forbidden):

    {"v": 1, "id": "request-1", "op": "hello"}

`id` is a nonempty ASCII identifier, at most 64 characters. Only `hello`,
`status`, and `next` are allowed. No shell commands, URLs, filenames, arbitrary
method dispatch, mutation commands or session-start operations are accepted.
Requests do not accept tokens, cookies, passwords, browsing history or page text.

Success: `{"v":1,"id":"request-1","ok":true,"result":{...}}`.
Failure: `{"v":1,"id":"request-1","ok":false,"error":{"code":"..."}}`.
Invalid identifiers are not echoed. Error text must not disclose local paths,
exception strings, secrets or malformed request contents.

`hello` reports engine/protocol versions, supported operations and
`execution_enabled: false`, without touching storage. `status` reports whether
a household exists, household civil date/timezone, mode, activity, effective
caps, observed counts, pause/running state and the shared Guard's start verdict.
`next` reports the same scheduler proposals as the CLI, including due/ran/
blocked/missed/later, with an explicit statement that these are not navigation
authorizations. Responses never consume a slot, change settings or append an
event. Reads use a read-only SQLite connection (or a private in-memory empty
store when none exists), never migrate the user's database. Read-only means no
application-state writes, not zero filesystem effects: SQLite may create or
update `poison.db-wal` / `poison.db-shm` coordination files for an existing WAL
database. Kernel-lock inspection also uses the existing guard file; it does
not initialize an absent guard.

Snapshot diagnostics are advisory: another process may change state immediately
after a reply. Each request reloads configuration and history. 4b must hold the
install-wide kernel lock and recheck the Guard immediately before authorizing
any action; a diagnostic verdict is never a capability token.

## Consequential Firefox constraints
- Firefox partitions third-party state by top-level site. Sharing a browser
  profile does not imply a universal cross-site tracker identity.
- Hidden tabs expose visibility state; background timers and animation frames
  may be throttled or stopped. A nominal dwell time does not prove ad exposure,
  human-like activity, or a profile change.
- Background scripts, not content scripts, own native messaging. A persistent
  `connectNative` port is needed for the future execution lifecycle; one-shot
  messages start a separate native process each time.
- Request minimal permissions with explicit consent. No history/cookies access,
  weakening of tracking protection, simulated interaction with account UI, or
  automatic real-profile installation is justified by this increment.
- The Mac household run reached fish-medication product pages. This is not
  evidence of human-health targeting or purchase; it is a navigation-policy
  boundary case to resolve before unattended real-profile execution.

## Sources (retrieved 2026-10-29)
Mozilla/MDN primary documentation:
- Native framing, lifecycle and caller arguments:
  https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Native_messaging
- Port lifetime:
  https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/API/runtime/connectNative
- Manifest schema, per-user registration locations:
  https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Native_manifests
- Cookie/storage partitioning:
  https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/State_Partitioning
- Background visibility and timer limits:
  https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API
- Permission capabilities:
  https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/permissions

These establish platform constraints, not evidence of Poison's effectiveness.
