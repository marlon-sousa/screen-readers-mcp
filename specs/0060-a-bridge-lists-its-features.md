# 0060 — A bridge lists its features, and version 1 is frozen at the release

Status: **agreed in conversation, 2026-12-04**, and implemented in the PR it
rides in. Board entry **11.40**. Answered in conversation on 2026-12-04: the freeze starts when this
PR merges (3.2); a failed tool call carries its sentence and a JSON block (4.4);
the macOS half is accepted on the macOS CI job, with no macOS live checks
(Part 8); and the `0.1.0-alpha.1` tags follow this PR. It goes together with [spec 0061](0061-one-key-notation-for-every-reader.md)
(board entry **11.41**): both change the contract before it is frozen, both change
every half, and they are implemented in one PR, because `poe conformance` drives
the real server against the real bridges and stays green only if every half
changes in the same commit. This spec rides in that PR, and the code starts on
its branch only once both specs are agreed.

The one-line summary:

> **A bridge says, in `hello`, exactly which features it serves, one name per
> feature; the server knows every feature and uses only those listed. From the
> first release on, a contract change either adds a feature name or is safe to
> ignore, and a gate fails the build when it is neither.**

---

## Part 1 — why

### 1.1 Two releases, two cadences

After the stack ending in #112 merges, the server and the NVDA bridge are tagged
and published separately (spec 0012). A user can run a newer server with an
older add-on, or the reverse. `hello` refuses a different `protocolVersion`,
reports `bridgeVersion` without comparing it, and announces **capabilities**,
which gate the tools.

### 1.2 Capabilities are the wrong unit

A capability names a group of commands, and a bridge claims the group whole.
That fails in three ways, and each was found in the conversation that produced
this spec:

1. **A group cannot grow.** A command added to `interact` reaches an old bridge
   that announced `interact` and does not know the command; it answers "unknown
   command" in the middle of a test. The only fix within capabilities is a new
   group per addition — `interact-extended`, then another — which does not last.
2. **A group is not uniform across readers.** `interact` bundles `announce` with
   `askUser`; a reader that can speak an announcement but has no way to collect
   a reply cannot claim it. `state` bundles reading browse mode with setting it,
   and a reader may allow the first and not the second.
3. **Levels inside a group do not fix it.** Numbering each group's additions
   (`interact: 2`) assumes a reader with level 2 has everything in level 1, and
   readers do not add features in the same order.

### 1.3 What gets listed, and what does not

Readers already differ. The NVDA bridge announces all twelve capabilities; the
VoiceOver bridge announces six (`bridges/voiceover/Sources/VoiceOverBridgeDomain/Controllers/Commands/Registry.swift`),
lacking braille, state, configuration, the log, page snapshots and the person
speaking first. The line between what is listed and what is not:

| Kind | Listed? | Examples |
|---|---|---|
| A command, or a set of commands that only work together | **Yes** | `getBraille`; the five speech commands |
| An addition after the release that an old peer would get wrong | **Yes**, as a new name | holding a key down; a `regex` switch on `waitForSpeech` |
| What a key, a setting path or a log line means on one reader | No: it passes through, and the reader's guidance describes it | which keys exist, NVDA's settings tree, layered keys pressed as a sequence |
| Something a reader refuses or cannot fill, said in its own answer | No: the agent learns it from the reply | a key the layout cannot produce; `attended: null` |
| An addition safe to ignore | No | `HelloResult.guidance`, `emittedAt` |

**The rule: list what the server must know before it sends, because otherwise
the bridge does the wrong thing quietly or the tool fails late. Do not list what
the bridge can say in its own answer, or what the server never interprets.**

### 1.4 Section 8's in-place policy has outlived its trigger

§8 lets version 1 be "amended in place until an external (non-Python) bridge
depends on it". The Swift VoiceOver bridge has depended on it since board entry
13.2. The release is where in-place amendment stops: after it, a changed shape
breaks software already in users' hands.

### 1.5 A defect found on the way

`protocol.py` types `HelloResult.capabilities` as `list[Capability]` and its
validator raises on any value outside the enum, so a Python consumer of a newer
bridge's `hello` would fail on a name it had not heard of — the opposite of §4's
rule. Nothing ships that reads `hello` in Python, but the replacement field must
not repeat it (2.4).

---

## Part 2 — features

### 2.1 The catalogue

A feature name is a **group**, a dot, and the **feature**. The group is a logical
heading and is never announced on its own. Four groups:

- **`input`** — acting on the computer as its user would.
- **`interact`** — the agent and the person at the machine talking to each other.
- **`query`** — reading what the reader says, shows or knows, changing nothing.
- **`controlScreenReader`** — changing the reader itself.

| Feature | Wire commands | NVDA bridge | VoiceOver bridge |
|---|---|---|---|
| `input.keys` | `pressGesture`, in the notation of spec 0061 | yes | yes |
| `input.text` | `typeText` | yes | yes |
| `interact.announce` | `announce` | yes | yes |
| `interact.ask` | `askUser`, `waitForUserReply` | yes | yes |
| `interact.listen` | `listenToUser` | yes | no |
| `query.speech` | `getSpeech`, `getLastSpeech`, `getNextSpeechIndex`, `waitForSpeech`, `waitForSpeechToFinish` | yes | yes |
| `query.braille` | `getBraille` | yes | no |
| `query.focus` | `getFocusInfo` | yes | yes |
| `query.state` | `getState` | yes | no |
| `query.config` | `getConfig` | yes | no |
| `query.log` | `getLog`, `getLogPosition`, `waitForLog` | yes | no |
| `query.page` | `getDocumentSnapshot` | yes | no |
| `query.guidance` | `getGuidance`, and `HelloResult.guidance` | yes | yes |
| `controlScreenReader.state` | `setState` | yes | no |
| `controlScreenReader.config` | `setConfig` | yes | no |
| `controlScreenReader.logLevel` | `setLogLevel` | yes | no |

So the NVDA bridge lists sixteen features and the VoiceOver bridge seven.
`hello`, `ping`, `echo` and `bye` are in no feature: they are how a session
exists, and version 1 gains no fifth.

Choices made in the conversation, recorded so they are not re-argued:

- **`interact.ask` covers both commands.** A reply exists only as the answer to a
  question, so a reader that can do one and not the other has nothing usable.
- **Reading and changing are separate features**, which is also why the group
  `controlScreenReader` exists: the server's ports already separate `State` from
  `StateWrite`.
- **Every feature is listed, including those every bridge has today.** "Every
  reader can" is a claim about readers not yet built, and listing costs nothing;
  with no exceptions, the server has one rule: not listed, not sent.
- **`input.touch` is reserved and not built.** Touch is its own command when it
  comes, with its own shape, because a tap has a position as well as a name.
- **The wire command names stay** (`pressGesture`, not `pressKeys`). The feature
  name carries the meaning, the agent sees tool names rather than wire names, and
  a rename would touch three bindings and every guidance document for nothing an
  agent can see.

### 2.2 The wire

- **`HelloResult.capabilities` is replaced by `features: [string]`**, changed in
  place before the freeze. `Capability` leaves the contract.
- **`Feature` is an enum of the catalogue's names**, and **open**: a consumer
  keeps a name it does not know and uses it for nothing (2.4).
- **A bridge lists a feature only when it serves all of it**: every command the
  feature names, and the meaning of every field that names it (2.3).
- **`PingResult.conversation`** is documented as `None` from a bridge without
  `interact.listen`, rather than without `converse`.
- **§4's capability table is replaced by the catalogue**, which is published in
  the schema (Part 4) and checked against `protocol.md` by a gate.

### 2.3 Growing after the release

- **A new command needs a feature name the baseline (Part 3) does not have.** It
  may be a new feature in an existing group (`query.navigator`) or in a new group.
- **A new field that an old peer would get wrong needs one too**, named after
  the feature it extends, one more segment: `input.keys.hold`. The server sends
  the field only to a bridge that listed the name; an old bridge never sees it.
- **A new field safe to ignore needs no name**, and is declared ignorable.
- **A new result field must be safe to ignore.** The consumer is the server, and
  a server already released cannot be taught to refuse. A result an old server
  would misread goes behind a named request field, so the bridge sends it only
  to a server that asked, or it is version 2.

### 2.4 Open and closed enums

An enum is **open** when every consumer must keep a value it does not know.
Three are, and all three flow only from a bridge to the server:

| Enum | Why it grows | What a consumer does with an unknown value |
|---|---|---|
| `Feature` | 2.3 grows it on purpose. | Keeps it; it enables nothing the consumer knows. |
| `Platform` | A bridge on a new operating system (spec 0061). | Keeps it, and reports it as the bridge sent it. |
| `ErrorCode` | A refusal may gain a reason. | Treats the error as ordinary and reports its message, as `BridgeError.Unwrap` in `server/adapters/bridge/json_lines_client.go` already does. |

**Every other enum is closed** and gains no value in version 1. A new value in a
request enum is rejected by an old bridge's validator; if one is ever needed, the
spec that needs it designs a feature name for single values.

---

## Part 3 — the freeze

### 3.1 The baseline

**`specs/wire/v1/baseline.json` is the contract as last released.** It is a
committed copy of `schema.json`. Against it, a change may only add, and never:

1. remove or rename a command, a `$defs` type, a property or a feature;
2. move a command to a different feature;
3. change a property's type;
4. make an optional property required, or add a required one;
5. add, remove or change a default — a peer that omits a field relies on it;
6. remove a value from an enum, or add one to a closed enum;
7. set `additionalProperties` to anything but `true`.

Every property added after the baseline has a default and declares either
**ignorable** or **requires `<feature>`**, and every command added after it names
a feature the baseline lacks.

### 3.2 When it moves

- **This PR writes it first**, so the alpha is built under the rules it ships with.
- **After that only `uv run poe freeze-wire` writes it**, copying `schema.json`
  over it, and only the PR that bumps a component's version for a release runs
  it. "In the baseline" therefore means "something a released build may speak";
  an addition made and removed between releases cost nothing.
- **Until `0.1.0` is tagged, a hand edit needs Marlon's approval in
  conversation**, the standing of raising a comment ceiling, so a wire defect the
  alpha finds may be fixed in place. **After `0.1.0` there is no such approval.**

### 3.3 Version 2

Anything 3.1 forbids bumps `PROTOCOL_VERSION` to 2 in a new `specs/wire/v2/`. The
server already keeps a list of the versions it accepts (`wire.SupportedVersions()`),
so a version-2 server keeps 1 in it for as long as released bridges speak it.
Nothing of version 2 is built here.

---

## Part 4 — where each rule is enforced

### 4.1 The contract (`shared/`)

- **`CommandShape` gains `feature: Feature | None`**; `None` is the four
  lifecycle commands. The catalogue becomes data.
- **A field's declaration is field metadata**, from two helpers:
  `ignorable()` and `requires(feature)`, each returning the mapping for
  `dataclasses.field(default=…, metadata=…)`. No field carries one yet.
- **`OPEN_ENUMS`** names `Feature`, `Platform` and `ErrorCode`. `_coerce`
  returns an unknown value of an open enum as its string instead of raising.
  All three are `StrEnum`, so comparing a kept string against a member works.
- **`schema.py` publishes it**: each command's `"feature"`; each enum fragment's
  `"title"`, and `"x-open": true` on the open three; `"x-ignorable": true` or
  `"x-requires": "<feature>"` on a declared property. JSON Schema ignores
  keywords it does not define, so none of this changes what validates.
- **`evolution.py`** (new): a pure function from the baseline and the current
  schema to a list of violations, one sentence each, naming the path.

### 4.2 The gates and tasks

- **`poe gate-freeze`** (new, in `poe gates`, so in `poe dev` and CI) runs
  `evolution.py` and lists every violation. Its last line names the two ways
  forward: an additive, declared change, or version 2.
- **`poe gate-schema` also checks the catalogue in `protocol.md`** against the
  schema's `feature` per command, both ways.
- **`poe freeze-wire`** (new, not a gate) copies `schema.json` to `baseline.json`.

### 4.3 The bridges

- **NVDA**: `registry.py`'s capability list becomes the sixteen features; the
  `hello` handler sends `features`.
- **VoiceOver**: `Registry.swift`'s list becomes the seven; `Capability.swift`
  becomes `Feature.swift` in the Swift binding, a string wrapper like today's so
  an unknown name never fails to decode; `Hello.swift` in both modules sends
  `features`. `scripts/drift.py --swift` checks the binding's names against the
  schema's `Feature` values.

### 4.4 The server

- **`entities.Capability` becomes `entities.Feature`**, keeping its `Meaning()`
  sentences, one per feature. `ToolCatalog` maps each tool to the feature it
  needs; `run_sequence` stays gated by its steps, each step naming its feature.
- **The ports split where a feature splits**, so a missing feature is still a
  missing collaborator rather than a runtime check:
  `ConfigAccessor` becomes `ConfigInspector` and `ConfigSetter`; `Interact`
  becomes `Announcer` and `Asker`; `LogReader` loses `SetLogLevel` to a new
  `LogLevelSetter`. The handshake hands each port over when its feature is
  listed.
- **`JSONLinesClient.call` refuses a command whose feature was not listed**,
  before writing anything, naming the feature. The ports make this unreachable;
  it is the guarantee if a port is ever wired to the wrong feature.
- **`wiregen` names enums by `title`**, deleting the `enumNames` table that
  today identifies each enum by its exact values and therefore fails on every
  new capability or error code; and emits `CommandFeature`, the generated map
  from command to feature.
- **What the agent is told**:

  | MCP surface | What it carries |
  |---|---|
  | Tool list (fixed at startup, spec 0022) | Every tool; each description names the feature it needs. |
  | `connect_reader`'s result | `features`, and one sentence naming in words what this reader does not offer. |
  | `screenreader://info` (live) | The listed features, each with its meaning. |
  | A tool call | Refused before sending when its feature is not listed, naming the feature and saying whether a newer add-on would offer it. |

- **A failed tool call carries a sentence and a JSON block.** The sentence
  comes first, for reading. A second text block follows, for branching on
  without matching wording: `{"error": "<code>", …}`, the code and that code's
  details. Every failure carries it; one with no particular cause is
  `{"error": "failed"}`. It cannot be `structuredContent`, which MCP checks
  against the tool's success schema. The codes:

  | Code | Details | When |
  |---|---|---|
  | `featureNotOffered` | `feature` | The connected reader did not list the feature the call needs. |
  | `notConnected` | — | No reader is connected. |
  | `userIsTyping`, `listenFirst` | — | The person holds the floor (spec 0058), from the bridge's `ErrorCode`. |
  | `invalidGesture` | `gesture`, `reason` | Spec 0061, 2.3: the bridge refused a gesture id and pressed nothing. |
  | `failed` | — | Anything else; the sentence says what. |

  So the server can pass on what a bridge knows, **`ErrorInfo` gains `data`**, an
  object of string values, default empty, ignorable: the details of the bridge's
  code. `ErrorCode` gains `invalidGesture`.

  `connect_reader`'s result changes shape, so the PR is a surface change:
  after it is built, the maintainer runs `/mcp reconnect screen-reader-testing`.
- **`testsupport`'s capability lists become feature lists**, and gain what
  today's lack (`EveryWireCapability()` has no `document`).

### 4.5 The documents

- `specs/wire/v1/protocol.md`: §3 (`hello`'s `features`), §4 (the catalogue
  replaces the capability table, the open enums, 2.3), §8 rewritten around Part 3,
  and the amendment log's last in-place entry.
- `shared/AGENTS.md`: "The wire shape may still change in place" becomes
  "Version 1 is frozen".
- `AGENTS.md`: the index row for `shared/AGENTS.md`, the paragraph after "What
  must match between them", and the VoiceOver row's "announces `speech`,
  `gestures`, …" sentence.
- `server/AGENTS.md`: the capability-port paragraph becomes per feature, and
  states the pattern for a field that requires a feature.
- `specs/0012-packaging-and-release.md`: the version-bump PR runs `poe freeze-wire`.
- `README.md`, `server/README.md`: wherever they say "capability".
- `ROADMAP.md`: entries 11.40 and 11.41.

---

## Part 5 — class/file layout

### 5.1 Shared contract and gates

| File | Role | Change |
|---|---|---|
| `shared/screenreader_wire/protocol.py` | The contract. | `Feature` (open) replaces `Capability`; `HelloResult.features`; `CommandShape.feature`; `ignorable()`, `requires()`; `OPEN_ENUMS` and its `_coerce` branch. Also spec 0061's notation. |
| `shared/screenreader_wire/schema.py` | Supporting construct, the pure schema builder. | Publishes `feature`, `title`, `x-open`, `x-ignorable`, `x-requires`. |
| `shared/screenreader_wire/evolution.py` (new) | Supporting construct, a pure checker. | `check_evolution(baseline, current) -> list[str]`; called by `scripts/drift.py`. |
| `shared/tests/unit/test_evolution.py` (new) | Tests. | One per rule of 3.1, each on a small hand-built pair, and the committed baseline against itself. |
| `shared/tests/unit/test_protocol.py`, `test_schema.py` | Tests. | Every non-lifecycle command has a feature; open enums keep unknown values and closed ones raise; the new keywords appear. |
| `specs/wire/v1/schema.json` | Generated. | Regenerated. |
| `specs/wire/v1/baseline.json` (new) | Generated, committed. | Written by `poe freeze-wire`. |
| `scripts/drift.py` | Gate script. | `--freeze`; `--schema` also checks the catalogue in `protocol.md`; `--swift` checks `Feature`. |
| `pyproject.toml` | Task list. | `gate-freeze` in `gates`; `freeze-wire`. |

### 5.2 The NVDA bridge

| File | Change |
|---|---|
| `domain/controllers/commands/registry.py` | The sixteen features. |
| the `hello` handler and its test | Sends `features`. |
| `tests/` fakes and support that name capabilities | Name features. |

### 5.3 The VoiceOver bridge

| File | Change |
|---|---|
| `Sources/ScreenReaderWire/Capability.swift` | Becomes `Feature.swift`. |
| `Sources/ScreenReaderWire/Commands/Hello.swift` | `features`. |
| `Sources/VoiceOverBridgeDomain/Controllers/Commands/Registry.swift`, `Hello.swift` | The seven features. |
| the five tests that name capabilities | Name features. |

### 5.4 The server

| File | Role | Change |
|---|---|---|
| `domain/entities/capability.go` | Entity. | Becomes `feature.go`: `Feature`, `Set`, `Meaning()`. |
| `domain/entities/tool_catalog.go`, `sequence_plan.go` | Entities. | Per feature. |
| `domain/ports/config_accessor.go` | Port. | Split into `config_inspector.go` and `config_setter.go`. |
| `domain/ports/interact.go` | Port. | Split into `announcer.go` and `asker.go`. |
| `domain/ports/log_reader.go` | Port. | Loses `SetLogLevel` to `log_level_setter.go` (new). |
| `domain/ports/session_dialer.go` | Port. | `ReaderConnection` holds the split ports. |
| `domain/controllers/tools/tool_context.go` and the tools | Controllers. | Accessors per feature; each tool names its feature. |
| `domain/controllers/tools/connect_reader.go` | Controller. | `features`, and the sentence of what is not offered. |
| `adapters/bridge/handshake.go` | Adapter. | Ports by feature; gives the client the listed set. |
| `adapters/bridge/json_lines_client.go` | Adapter. | Refuses an unlisted feature in `call`. |
| `adapters/mcp/tools_resource.go` | Adapter. | Describes features. |
| `tools/wiregen/main.go` | Generator. | Enums by `title`; `CommandFeature`. |
| `adapters/wire/wire.gen.go` | Generated. | Regenerated. |
| `testsupport/bridge.go`, `testsupport/connection.go` | Test support. | Feature lists. |

Every changed Go file's `_test.go` changes with it.

---

## Part 5a — amendments made while implementing (2026-12-04), each with its why

- **A failure's code crosses from adapter to MCP by a structural interface.**
  `tools.CodedFailure` (`FailureCode()`, `FailureDetails()`) is satisfied by
  `tools.FeatureError`, the dispatcher's `FloorError`, and the bridge adapter's
  `BridgeError` and `FeatureNotListedError`; the MCP binding finds it with
  `errors.As`. Why: `adapters/bridge` must not import `domain/controllers/tools`,
  and a shared error type would have had to live in one of them.
- **A refusal does not say whether a newer add-on would offer the feature.** 4.4's
  table promised it; the server has no knowledge of any reader's later releases,
  so the sentence names the feature, the reader and what the feature means, and
  stops there.
- **`wiregen` emits functions, not maps**: `CommandFeature(cmd)` is a switch, and
  the key tables of spec 0061 are `KeyNotations()` and `ReaderKeyAliases()`, each
  built afresh per call. Why: the server has no package-level mutable state.
- **`tests/integration/mcp_capability_gate_test.go` is renamed
  `mcp_feature_gate_test.go`**, and every test that said capability says feature.

## Part 6 — what is deliberately not built

- **Version 2, or negotiating versions.**
- **A feature name for a single enum value.** No closed enum needs to grow.
- **A central check of fields that require a feature.** The tool that sets the
  field checks; the first such field decides whether `call` should too.
- **A check against git history.** The baseline is a file, so the gate needs no
  tags and works the same on a fork.
- **`input.touch`.**

## Part 7 — honest limits

- **"Ignorable" is a judgement.** The gate makes the author declare it; review
  judges whether it is true.
- **A change of meaning under an unchanged shape is invisible to the gate.** The
  rules forbid it; only the conformance tier might notice.
- **The baseline protects only what was frozen**, and only if the release bump
  runs `poe freeze-wire`; spec 0012's steps carry it and nothing enforces it.

## Part 8 — live checklist

Carried by the PR body, shared with spec 0061:

- [ ] Connecting to NVDA reports sixteen features, and `screenreader://info`
      lists them with their meanings.
- [ ] A tool whose feature is not listed is refused before anything reaches
      the bridge, with the sentence first and
      `{"error": "featureNotOffered", "feature": …}` after it.

The macOS half has no live items: it is accepted when the macOS CI job passes,
which builds the VoiceOver bridge, runs its tests and drives the real server
against it.
