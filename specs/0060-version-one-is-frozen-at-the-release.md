# 0060 — Version 1 is frozen at the release

Status: **proposed in conversation, 2026-12-04; not yet agreed.** Board entry
**11.40**, the shared contract and the server, one PR. This spec rides in that
PR, and the code starts on its branch only once the spec is agreed.

The one-line summary:

> **From the first release on, a server and a bridge of any two versions either
> work together correctly or refuse each other at `hello` — never half-work. A
> new behaviour that an older peer would get wrong is announced as a new
> capability, and a gate fails the build when a change to the contract breaks
> that.**

---

## Part 1 — why

### 1.1 Two releases, two cadences

After the stack ending in #112 merges, the server and the NVDA bridge are tagged
and published separately (spec 0012). A user can download a newer server and keep an older
add-on, or the reverse, and nothing makes them upgrade together.

What `hello` checks today:

- **`protocolVersion` must be equal**, or the handshake is refused (§3, §8 of
  `specs/wire/v1/protocol.md`).
- **`capabilities` gate the tools.** The server hands a tool its port only when
  the bridge announced the capability that port belongs to
  (`server/adapters/bridge/handshake.go`), and keeps an unknown capability string
  rather than rejecting it.
- **`bridgeVersion` is reported and never compared.**
- **Unknown object fields are ignored** in both directions (§2).

### 1.2 What that already protects, and what it does not

Each row is a change made after `0.1.0`, seen from the two mixed pairings:

| Change | Newer server, older bridge | Newer bridge, older server |
|---|---|---|
| A new command under a **new** capability | The old bridge does not announce it, so the tool answers a capability error. Correct. | The old server ignores the unknown capability and never sends the command. Correct. |
| A new command under an **existing** capability | The old bridge announced the group, so the server sends the command and gets "unknown command" in the middle of a test. **A late failure that names the wrong thing.** | Correct. |
| A new request field whose meaning matters (for example a `repeat` count on `pressGesture`) | The old bridge ignores the unknown field, presses once and **reports success. Silently wrong.** | Correct: the old server never sends it. |
| A new field that is only a hint (as `HelloResult.guidance` was, §8) | Ignored; the result is still right. Correct. | Correct. |
| A new value in a request enum (a new `LogLevel`) | The old bridge's validator rejects the request. A failure, but a confusing one. | Correct. |
| A field renamed, removed, retyped, made required, or given a new default | **Breaks in one direction or both.** | **Breaks in one direction or both.** |

Rows 1, 4 and the second column are already safe. This spec is about rows 2, 3,
5 and 6.

### 1.3 Section 8's own trigger has already fired

§8 says version 1 "may be amended in place until an external (non-Python) bridge
depends on it". The VoiceOver bridge is a Swift binding of the contract (board
entry 13.2 onward), so that condition was met months ago and the in-place policy
outlived it. The release is where that stops, because from then on a changed
shape breaks software already in users' hands rather than two halves of one
checkout.

### 1.4 A defect found while reading for this

The Python binding contradicts §4. `HelloResult.capabilities` is typed
`list[Capability]`, and `protocol.py`'s validator raises on any value outside
the enum, so a Python consumer reading a newer bridge's `hello` would fail on the
first capability it had not heard of. Nothing ships that does this today — the
NVDA bridge writes `hello` and never reads one, and the server is Go — but a
contract that is about to be frozen must not carry a binding that breaks its own
compatibility rule. It is fixed here (2.4).

---

## Part 2 — the rules

Each rule is enforced where Part 3 says. Once this spec is agreed, Part 2 is
**Decided**.

### 2.1 The baseline

**Version 1 is frozen by a committed copy of the schema,
`specs/wire/v1/baseline.json`.** `schema.json` stays what it is — generated from
`protocol.py`, the contract as it stands on this commit — and the baseline is
the contract as it was last released. Against the baseline, a change may
**only add**. It may never:

1. remove or rename a command, a `$defs` type, or a property;
2. change a property's type;
3. make an optional property required, or add a required one;
4. add, remove or change a property's default — a peer that omits a field relies
   on its default, so changing the default changes what the peer asked for;
5. remove a value from an enum, or add one to a closed enum (2.4);
6. set `additionalProperties` to anything but `true`.

**When the baseline moves.** It is written for the first time by this PR. After
that, only `uv run poe freeze-wire` writes it, which copies `schema.json` over
it, and only the PR that bumps a component's version for a release runs it, so
"in the baseline" means "something a released build may speak". An addition made
and then removed between two releases was never released, and costs nothing.

**Until `0.1.0` is tagged, the baseline may be edited by hand with Marlon's
approval in conversation**, the same standing as raising a comment ceiling. The
alpha exists to find problems, and a wire defect found by it may be fixed in
place. After `0.1.0` there is no such approval: an incompatible change is
version 2 (2.5).

### 2.2 A new command gets a new capability

**Every command belongs to exactly one capability, except the four lifecycle
commands** (`hello`, `ping`, `echo`, `bye`), which belong to none and are
complete — version 1 gains no fifth.

**A command added after the baseline belongs to a capability the baseline does
not have.** It never joins an existing group, because an old bridge that
announced the group would receive a command it cannot serve (row 2). This is
what the contract already did by habit — `getDocumentSnapshot` came with
`document`, `listenToUser` with `converse` — made a rule.

A capability may group several new commands added together. It may also gate a
field and no command at all (2.3); `guidance` is the precedent for a capability
that is not a set of commands (§4).

### 2.3 A new field is optional, and says what an old peer does with it

Every property added after the baseline has a default (rule 3 of 2.1), and
**declares one of two things**:

- **Ignorable.** An old peer that does not know the field still does the right
  thing. The test is one sentence the author writes and the reviewer judges:
  *"a peer that ignores this behaves correctly, because …"*. A hint, an extra
  description, an extra report alongside a result that is still true without it.
- **Gated by a capability.** An old peer would act wrongly without it. The field
  names the capability that must be announced before it may be sent, and the
  server sends it only to a bridge that announced it.

**Request fields** (server to bridge) may take either declaration. **Result
fields** (bridge to server) must be ignorable: the consumer is the server, and a
server already released cannot be taught to refuse. A result change an old server
would misread is either put behind a gated request field — so the bridge sends
the new result only to a server that asked for it — or it is version 2.

**Naming a capability that gates a field.** A capability that adds a new
command group is a plain word, as today (`document`, `converse`). One that gates
a field on an existing command is the group, a dot and the feature:
`gestures.repeat`. The dot says, to anyone reading `screenreader://info`, which
tools the capability changes. (Open question 1 in Part 7.)

### 2.4 Two enums are open; every other enum is closed

An enum is **open** when every consumer must keep a value it does not know
instead of rejecting it. Two are, and they are exactly the two that only flow
from a bridge to the server:

| Enum | Why it may grow | What a consumer does with an unknown value |
|---|---|---|
| `Capability` | Rule 2.2 grows it on purpose. | Keeps the string; it gates nothing the consumer knows (§4). |
| `ErrorCode` | A refusal may gain a reason. | Treats the error as an ordinary failure and reports its message. The server does this today: `BridgeError.Unwrap` in `server/adapters/bridge/json_lines_client.go` maps the codes it knows and returns nothing for the rest. |

**Every other enum is closed**, and adding a value to one is not an allowed
change in version 1. The case that would want it — a new value in a request enum,
such as a `LogLevel` — is row 5: an old bridge rejects it. If that is ever
needed, the spec that needs it designs gating for single values; this one does
not build it (Part 6).

The Python validator is brought into line: for an open enum, a value it does not
know is kept as its string instead of raising (Part 3.1).

### 2.5 Anything else is version 2

A change the rules above do not allow bumps `PROTOCOL_VERSION` to 2 and ships a
new `specs/wire/v2/`. The server already lists the versions it accepts
(`wire.SupportedVersions()` in the generated binding), so a version-2 server
keeps 1 in that list for as long as released bridges speak it. Nothing of
version 2 is built here; this spec only says it is where an incompatible change
goes.

### 2.6 What the bridges do

Nothing changes in either bridge. A bridge announces a capability only when it
serves everything under it — every command in the group, and, for a gated field,
the field's meaning. That is already how both announce.

---

## Part 3 — where each rule is enforced

### 3.1 The contract (`shared/`)

- **`CommandShape` gains `capability: Capability | None`.** `None` is the
  lifecycle four; every other entry of `COMMAND_SHAPES` names its group. This
  makes §4's table data rather than prose, for the first time.
- **A field's declaration is dataclass field metadata**, through two helpers in
  `protocol.py`: `ignorable()` and `gated_by(capability)`, each returning the
  metadata mapping for `dataclasses.field(default=…, metadata=…)`. Stdlib only,
  as invariant 1 requires. No field carries one yet: every existing field is in
  the baseline.
- **`OPEN_ENUMS`** is a module constant naming `Capability` and `ErrorCode`, and
  `_coerce` consults it: a value an open enum does not know is returned as its
  string. The field annotations do not change. `StrEnum` members are strings, so
  a consumer comparing against `Capability.SPEECH` reads a kept string correctly.
- **`schema.py` publishes all of it**:
  - each command gets `"capability"`: its group, or `null`;
  - each enum fragment gets `"title"`, its enum's name, and the open ones also get
    `"x-open": true`;
  - a declared property gets `"x-ignorable": true` or `"x-gatedBy": "<capability>"`.

  JSON Schema ignores keywords it does not define, so none of this changes what
  the schema validates.
- **`evolution.py` is new: the checker.** It is a pure function from two parsed
  schemas, the baseline and the current one, to a list of violations, one
  sentence each, naming the path. It checks 2.1 to 2.4 and nothing else. Like
  `schema.py`, it is not synced into the add-on.

### 3.2 The gates

- **`poe gate-freeze`** (new, in `poe gates`, so in `poe dev` and CI):
  `scripts/drift.py --freeze` runs `evolution.py` on `baseline.json` and
  `schema.json`, and fails with every violation listed. Its last line names the
  two ways forward: make the change additive and declared, or make it version 2.
- **`poe gate-schema` also checks §4's table.** The table in `protocol.md` is
  parsed and compared with the schema's `capability` per command, both ways, so
  the published document cannot drift from the data — the defect §4 itself
  records once already (board entry 11.24(a)).
- **`poe freeze-wire`** (new, not a gate): copies `schema.json` to
  `baseline.json`. Spec 0012's release steps gain it.

### 3.3 The server

- **`wiregen` names enums by `title`.** Today `server/tools/wiregen/main.go`
  identifies each enum by its exact set of values (`enumNames`), so adding a
  capability or an error code fails the generator until a hand edit. With
  `title` in the schema, the map goes, and an open enum grows by a
  `protocol.py` edit alone.
- **`wiregen` emits `CommandCapability`**, the generated map from each command
  to its group, lifecycle commands absent.
- **`JSONLinesClient.call` refuses a command whose capability was not
  announced**, before writing anything, with an error that names the capability.
  The ports are already one per capability, so this should never fire; it is
  what turns row 2 into a clear refusal if a port is ever wired to the wrong
  group. The handshake gives the client the announced set.
- **A gated request field is checked by the tool that sets it**: it reads the
  session's capabilities through `ToolContext` and refuses, naming the
  capability, rather than sending. No field is gated yet, so this is the pattern
  `server/AGENTS.md` states for the first one, not code written now.
- **`testsupport.EveryWireCapability()` gains `document`**, which it lacks today
  — the drift this spec exists to stop, in miniature.

### 3.4 The documents

- `specs/wire/v1/protocol.md`:
  - §4 states 2.2, the open enums of 2.4, and the dotted names of 2.3;
  - §8 is rewritten around 2.1 to 2.5, and the amendment log gains this entry,
    the last in-place amendment version 1 receives.
- `shared/AGENTS.md`: "The wire shape may still change in place" becomes "Version
  1 is frozen", stating the rules in brief and pointing at §8 and this spec.
- `AGENTS.md`: the index row for `shared/AGENTS.md`, and the paragraph after
  "What must match between them", stop describing the in-place policy.
- `server/AGENTS.md`: one paragraph on the gated-field pattern (3.3).
- `specs/0012-packaging-and-release.md`: the version-bump PR runs `poe
  freeze-wire`.
- `ROADMAP.md`: entry 11.40, and the next-free-number line.

---

## Part 4 — class/file layout

### 4.1 Shared contract

| File | Role | Collaborators |
|---|---|---|
| `shared/screenreader_wire/protocol.py` (changed) | The contract. Gains `CommandShape.capability`, `ignorable()`, `gated_by()`, `OPEN_ENUMS`, and the open-enum branch of `_coerce`. | Synced verbatim into the add-on; read by `schema.py`. |
| `shared/screenreader_wire/schema.py` (changed) | Supporting construct, the pure schema builder. Publishes command capabilities, enum titles, `x-open`, `x-ignorable`, `x-gatedBy`. | Reads `protocol.py`; its output is `schema.json`. |
| `shared/screenreader_wire/evolution.py` (new) | Supporting construct, a pure checker: `check_evolution(baseline, current) -> list[str]`. | Reads two parsed schemas; called by `scripts/drift.py`. |
| `shared/tests/unit/test_evolution.py` (new) | Its tests: one per rule of 2.1 to 2.4, each on a small hand-built pair of schemas, plus "the committed baseline against itself is clean". | — |
| `shared/tests/unit/test_protocol.py` (changed) | Every command but the lifecycle four has a capability; an open enum keeps an unknown value; a closed one still raises. | — |
| `shared/tests/unit/test_schema.py` (changed, or its existing equivalent) | The new keywords appear where they should. | — |
| `specs/wire/v1/schema.json` (regenerated) | Generated artifact. | Written by `schema.py`. |
| `specs/wire/v1/baseline.json` (new) | Generated artifact: the released contract. | Written by `poe freeze-wire`; read by the freeze gate. |

### 4.2 Gates and tasks

| File | Change |
|---|---|
| `scripts/drift.py` | `--freeze`, running `evolution.py` through `uv run` in `shared/`, as `--schema` runs `schema.py`; `--schema` also compares §4's table. |
| `pyproject.toml` | `gate-freeze` in `gates`; `freeze-wire`. |

### 4.3 The server

| File | Role | Change |
|---|---|---|
| `server/tools/wiregen/main.go` | Supporting construct, the generator. | Enums named by `title`; `enumNames` deleted; emits `CommandCapability`. |
| `server/adapters/wire/wire.gen.go` | Generated artifact. | Regenerated. |
| `server/adapters/bridge/json_lines_client.go` | Adapter. | Holds the announced set; `call` refuses an unannounced group. |
| `server/adapters/bridge/json_lines_client_test.go` | Test. | An unannounced group is refused and nothing is written. |
| `server/adapters/bridge/handshake.go` | Adapter. | Hands the announced set to the client. |
| `server/testsupport/bridge.go` | Test support. | `document` added to `EveryWireCapability()`. |

### 4.4 Not touched

The NVDA bridge, the VoiceOver bridge and the Swift binding. The Swift drift
gate reads the schema, so it is checked to pass over the new keywords; if it
does not, ignoring them there is a change to `scripts/swift_wire_binding.py`
and is listed in the PR.

---

## Part 5 — what is deliberately not built

- **Version 2, or any negotiation of versions.** 2.5 says where an incompatible
  change goes; building the second version waits for the first change that
  needs it.
- **Gating a single enum value.** No closed enum needs to grow today.
- **A central check of gated fields in `call`.** It would need every gated field
  omitted when unset, and there is no gated field to test it with. The first one
  decides.
- **A check against git history.** The baseline is a file in the tree, so the
  gate needs no tags, no fetch depth, and works the same on a fork.

---

## Part 6 — honest limits

- **"Ignorable" is a judgement.** The gate makes the author declare it, and
  cannot tell whether the declaration is true. Review judges the sentence in
  2.3.
- **A change of behaviour under an unchanged shape is invisible to the gate.** A
  bridge that starts reading `graceMs` as seconds passes every check. The rules
  still forbid it — it is a changed meaning, which is version 2 — and the
  conformance tier, which drives the real server against the real bridges, is
  the only test that might notice.
- **The baseline protects only what was frozen.** Between two releases, an added
  field can be removed again without the gate noticing, which is correct, since
  nothing released spoke it — provided the release bump really runs `poe
  freeze-wire`. Spec 0012's steps carry it; nothing enforces it.

---

## Part 7 — open questions

1. **The dotted names for field-gating capabilities** (2.3): `gestures.repeat`,
   or plain words like every capability so far?
2. **When the freeze starts**: when this PR merges (proposed: the alpha is then
   built under the rules it will be released under, and 2.1 allows a fix before
   `0.1.0` with approval), or only at the `0.1.0` tag?

## Part 8 — live checklist

None. Nothing here touches a reader: the change is to the contract's metadata,
two gates, the generator and one guard in the server's client, all covered by
the headless suites, the Go tests and the conformance tier.
