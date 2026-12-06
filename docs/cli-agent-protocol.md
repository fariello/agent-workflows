# Agent protocol reference: parsing `aw.agent/v1`

This is the reference for programs and agents that consume `aw` output as data. It summarizes
the wire format and links to the full normative rules in the
[CLI Output Mode Contract](cli-output-contract.md). For the interactive terminal view, see the
[Human TTY guide](cli-human-guide.md).

## When you get machine output

`aw` emits the machine format only when you pass `--agent` (or `--json`) explicitly. Piping or
redirecting stdout does not switch the format; piped stdout remains human-readable text. (An
earlier proposal for an automatic non-TTY hard cutover was RETRACTED on 2026-09-10; see
[CLI Output Mode Contract](cli-output-contract.md) section 9). If you previously scraped text, read
the [migration guide](cli-migration.md).

- `--agent`: compact `aw.agent/v1` JSONL (one record per line).
- `--json`: pretty-printed full `CommandResult` JSON (more verbose; envelope fields are home-path redacted while `data` remains an unredacted passthrough per spec `69pev-qin86` Section 2.4).
- `--agent` and `--json` (or `--format`) together is a usage error and exits `2`.

## The record envelope

Every `aw.agent/v1` record is a single line of compact JSON. The mandatory envelope fields:

| Field | Meaning |
| --- | --- |
| `schema` | Always `aw.agent/v1`. Check this before trusting the record. |
| `kind` | One of `result`, `summary`, `item`, `error`. |
| `cmd` | The command that produced the record. |
| `exit` | The agent record exit classification: `0`, `1`, or `2` (a contract of the `aw.agent/v1` envelope; non-agent run commands carry a wider exit vocabulary documented in [CLI Output Mode Contract Section 3.1](cli-output-contract.md#31-run-execution-exit-vocabulary)). |
| `outcome` | The semantic outcome word (see below). |
| `verified` | Boolean: was the claim actually verified? |
| `complete` | Boolean: was the work complete (not truncated or partial)? |

A single-shot command emits one `result` (or `error`) record. A stream emits zero or more
`item` records followed by exactly one `summary` record.

## Outcomes and exit codes

The outcome vocabulary is a closed set. The positive outcomes (`clean`, `ok`, `conforms`) may
NEVER appear with `verified: false` or with an incomplete non-preview state; the schema
validator rejects such greenwashing. Exit code parity is enforced:

- `exit: 0` pairs with a positive or neutral outcome (`clean`, `ok`, `conforms`, `preview`,
  `stale`, `skipped`).
- `exit: 1` pairs with `findings` or `fail`.
- `exit: 2` pairs with `error` or `cannot-run` (and the record `kind` is `error`).

Parse the terminal record's `exit` and compare it to the process return code; they must agree.

When a record constructed by a command fails schema validation during rendering, it is replaced by a conforming `kind: error` record carrying `exit: 2` and `outcome: "error"` rather than crashing with a traceback. The substitute record reports rule text only, preserving field names and naming the violated rules while discarding the offending values (such as unsanitized absolute paths or ANSI escapes) to prevent secondary leaks.

## Findings and severity

`findings` counts every diagnostic regardless of severity and its meaning is unchanged. `findings_by_severity` is an optional, additive object present only when the record carries diagnostics, with keys `error`, `warning`, `info` summing to `findings`. The exit code, not `findings`, is the verdict, so a `findings` count of nonzero beside `exit: 0` means advisories only.

## Stream truncation is honest

When a stream is bounded (for example with `--limit`), the terminating `summary` record retains
the full accounting so you never silently lose data:

- `total`: how many items existed.
- `emitted`: how many were printed.
- `omitted`: how many were withheld (`emitted + omitted == total`).
- `complete`: `false` when anything was omitted.
- `next`: a ready-to-run command that would fetch the rest.

## Token control

The machine format is compact by default (short identifiers, counts instead of long lists).
Three escape hatches tune the token cost:

- `--fields <a,b,c>`: project each record down to the requested fields. The mandatory envelope
  (`schema`, `kind`, `cmd`, `exit`, `outcome`, `verified`, `complete`) is always retained. A projection
  additionally retains whatever the record kind requires to remain valid, including a summary's `total`,
  `emitted`, and `omitted` (so `emitted + omitted == total` remains verifiable to distinguish a bounded
  answer from a complete one) and a preview result's `applied`. A projection also preserves `next`
  whenever present: a continuation command cannot be reconstructed by the caller, so dropping it would
  leave a truncated record (`complete: false`) without the ready-to-run command needed to follow `next`
  and fetch the remainder. A projection never yields a record that fails validation, so `--fields` is safe
  to pass on any command.
- `--limit <N>`: bound payload emission to at most `N` items. For streaming commands (such as
  `runs query`), it bounds item emission with the terminating `summary` record carrying `total`,
  `emitted`, `omitted`, and a `next` continuation command (see `## Stream truncation is honest`
  above); for single-record commands (`check`, `search`), it bounds the in-record payload
  (`diagnostics`, `matches`) with the same counts and continuation. Reach is not yet uniform across
  every command accepting the flag (see backlog `56zuv-gan11`): `find` stream bounding is not yet honored,
  and mutating verbs (`group`, `rename`) ignore it. On the index verbs (`index`, `research index`),
  it is ignored: INDEX files are no longer generated, `aw index rebuild` rebuilds the local cache,
  and `aw index <type>` is an alias.
- `--verbose`: include full nested diagnostics, change details, and evidence dictionaries.

## Example records

Clean empty query result for unfiltered or vocabulary query (`exit: 0`):

```json
{"schema":"aw.agent/v1","kind":"summary","cmd":"find","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true}
```

Zero-match selector refusal (`exit: 2`):

```json
{"schema":"aw.agent/v1","kind":"error","cmd":"find","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"findings":1,"unresolved_selectors":["zzzzzz"],"unresolved_targets":["zzzzzz"],"error":"no artifact matched selector 'zzzzzz'; searched plans","next":"aw find plans"}
```


Clean result (`exit: 0`):

```json
{"schema":"aw.agent/v1","kind":"result","cmd":"status","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"next":null}
```

Domain findings (`exit: 1`):

```json
{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"findings":2,"findings_by_severity":{"error":2,"warning":0,"info":0},"diagnostics":[{"location":"a.md","rule":"check.name-nonconformant"}],"next":"aw group plans x --set y"}
```

Truncated stream summary:

```json
{"schema":"aw.agent/v1","kind":"summary","cmd":"find","outcome":"clean","exit":0,"total":10,"emitted":3,"omitted":7,"complete":false,"next":"aw find plans --agent --limit 10"}
```

Cannot-run error (`exit: 2`):

```json
{"schema":"aw.agent/v1","kind":"error","cmd":"project","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"next":"aw project status"}
```

## Recommended consumption pattern

1. Read stdout line by line; parse each line as JSON.
2. Confirm `schema == "aw.agent/v1"`.
3. Route on `kind`. Accumulate `item` records until the `summary`.
4. Trust the terminal record's `outcome`, `exit`, `verified`, and `complete` for the verdict.
5. Never treat `exit: 1` as a crash; it means real findings.
6. If `complete` is `false`, follow `next` to fetch the remainder.

## Stability

Additive, optional fields within `aw.agent/v1` are backward compatible. Any breaking change to
record shape or field meaning bumps the version to `aw.agent/v2`. Pin your parser to the
`schema` string and tolerate unknown fields.
