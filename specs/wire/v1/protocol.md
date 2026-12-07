# nvda-mcp wire protocol — v1

The published contract between an **MCP server** and a **screen-reader bridge**.
This is the human half of the contract; [`schema.json`](schema.json) beside it is
the machine half, generated from the reference Python implementation
(`shared/screenreader_wire/protocol.py`) so shapes and prose cannot disagree.

A bridge author in any language implements this document plus the schema. The
NVDA bridge (`bridges/nvda/`) is the reference implementation; JAWS and TalkBack
bridges are anticipated (see
[spec 0005](../../0005-multi-reader-direction.md)) and would speak this same
contract with reader-specific values.

`protocolVersion` for this document is **1**. It is a pre-release version with no
external consumers yet, so it may still be amended in place; once a non-Python
bridge depends on it, changes go through a version bump.

## 1. Transport and framing

- The bridge **listens**; the server **dials**. Three rules govern every
  connection ([spec 0057](../../0057-a-reader-on-another-machine.md), Part 1):
  1. **Any connection that leaves the machine is encrypted and authenticated.**
     There is no "trusted network" exception.
  2. **A local connection carries no password.** The operating system protects
     it: the named pipe admits only its owner, and the Unix socket relies on its
     file permissions.
  3. **TCP always means TLS and a password**, on loopback too. Unprotected TCP
     is not a transport.
- A bridge may offer either (or both, config-selectable) of exactly **two**
  transports:
  - the **local endpoint**: an endpoint that is not the network at all,
    reachable only from this machine and only by this user. It is a
    *requirement*, not a mechanism — **which mechanism it is, is the host's
    business** (spec 0044), and both sides resolve it from the same bare
    **name** rather than agreeing on a path.
  - **TLS** over TCP, on an address and port a person chose, with the bridge
    identified by a pinned public key and the caller proving a password before
    `hello` (§1.1). An Android TalkBack bridge reached over an `adb`-forwarded
    or Wi-Fi socket, anticipated in spec 0005, would use this transport and
    still be the listener.
  Either way the framing and every command below are identical: the choice of
  transport is a connection-establishment detail, invisible once `hello` has
  completed. Only TLS adds anything before `hello`: the preamble of §1.1.
- **Resolving the local endpoint.** Given the endpoint name `<name>`:
  - **Windows** — a **named pipe** at `\\.\pipe\<name>` (spec 0010),
    rejecting remote clients (`PIPE_REJECT_REMOTE_CLIENTS`) and restricted by
    DACL to the owning user, which is the pipe analogue of the loopback-only
    bind. The NVDA bridge's default is `\\.\pipe\nvdaMcpBridge`
    (`DEFAULT_PIPE_NAME`).
  - **POSIX** — a **Unix domain socket** at
    `$XDG_RUNTIME_DIR/screenreader-mcp/<name>.sock` when `XDG_RUNTIME_DIR` is
    set, and at `~/.screenreader-mcp/<name>.sock` otherwise. The directory is
    mode **0700**, and that is where the same "only this user" property comes
    from — a filesystem path with filesystem permissions, enforced by the same
    kernel that enforces the rest of the filesystem.
  A server or a bridge MAY also accept an endpoint written out as a full
  **path** instead of a name, as a deliberate override. What must not vary per
  host is the *shipped default*, which is why the name is what travels.
- **The listener's obligations on POSIX**, because a socket file outlives the
  process that made it and a pipe does not:
  - create the directory with mode `0700` if it is absent;
  - **unlink the socket path before binding**, or a bridge cannot restart;
  - unlink it again on exit, best effort. A file left behind by a crash reads
    to a dialing server as *listening*, and the dial then fails; unlinking is
    what keeps that to a crash rather than a routine outcome.
  - keep the path within **103 bytes**. `sun_path` is 104 bytes on macOS
    (108 on Linux) including its terminator, and the kernel's answer to a
    longer path is `invalid argument`, which names neither the limit nor the
    path. Both sides SHOULD check the length where the endpoint is configured
    and say so plainly.
- **Endpoint naming convention.** A bridge offering a local endpoint SHOULD
  name it `<reader>McpBridge`, where `<reader>` is the same value the bridge
  sends as `hello`'s `reader.name`. The convention exists so that a server can
  ship a sane default endpoint for a reader — one entry that works on every
  host — and a user can predict the name when configuring one by hand. It is a
  naming rule only: it confers no trust, a server never infers an endpoint from
  the namespace, and `hello` remains the sole authority on which reader actually
  answered. The NVDA bridge already satisfies it (`nvdaMcpBridge`,
  `reader.name = "nvda"`).
- Framing is **JSON Lines**: each message is one JSON **object**, UTF-8 encoded,
  serialized without embedded newlines, terminated by a single `\n`. A reader
  reassembles chunks into newline-delimited frames and must drain any complete
  buffered lines before polling the socket again, so a message that already
  arrived is never lost to a later idle timeout.
- One object per line. A line that is not a JSON object (a JSON array, scalar,
  or malformed text) is a protocol fault — see §2.

### 1.1 TLS

The transport for a bridge on another machine, and the only TCP transport
(rule 3 above).

**The connection.** TCP, then **TLS 1.3 only**, on both sides. The bridge
presents a certificate over its own key pair, which it may sign itself; the
dialer ignores every property of the certificate except its public key, so a
certificate can be reissued over the same key without breaking anything. There
is **no default address or port**: where a bridge listens on a network is a
decision a person makes.

**The pin.** A bridge is identified by the hash of its public key:

- the pin is `sha256=` followed by the SHA-256 of the **DER-encoded
  SubjectPublicKeyInfo**, in **unpadded base64url** (RFC 4648 §5) — always 43
  characters after the prefix, and only the canonical encoding, whose last
  character carries no bits beyond the 32 bytes;
- the dialer compares the pin it was configured with against the key the bridge
  presented, **before sending anything**. A mismatch ends the connection, so a
  wrong bridge never receives the password.
- nothing in a pin is secret: it lets a dialer recognise a bridge, not
  impersonate it. How a person carries a bridge's address, port and pin to a
  server is the server's concern, not the contract's.

**The preamble.** After the handshake and the pin check, and before `hello`,
the two sides exchange exactly two JSON lines, framed as everywhere else:

1. The dialer sends `{"type": "authenticate", "password": "…"}`
   (`AuthenticateRequest`).
2. The bridge answers with either `{"type": "authenticated"}`
   (`Authenticated`), after which the session proceeds exactly as on the local
   endpoint from §3 on, or `{"type": "refused", "reason": "…", "message": "…"}`
   (`Refused`), after which it **closes the connection**.

The three shapes are in `schema.json` under `preamble`, keyed by `type`. Every
field is required, and a line whose `type` is not the one expected is a fault.

**Refusals.** `reason` is one of:

| `reason` | When | What `message` says |
|---|---|---|
| `wrong-password` | The password does not match. | Only that. Never how many attempts remain. |
| `locked-out` | This remote address failed too often. | When the address may try again. |

- `reason` travels as a plain string. A consumer that meets a reason it does not
  know still treats the line as a refusal and shows its `message`.
- How many failures lock an address out, and for how long, is the bridge's
  policy, not the contract's; the NVDA bridge's is in spec 0057, Part 2.3.

**A bridge in use closes the door.** A bridge serves one session at a time. While
one is active it accepts each new connection only to **close it at once**: over
TLS **before the handshake**, and on the local endpoint before reading anything.
No password is read and no line is written, so nothing counts towards a lockout
and the caller learns only that the endpoint answered and hung up. A server
therefore reads a TLS handshake ended by the bridge closing the connection, or a
local connection closed before any response to `hello`, as "the bridge closed
the connection at once: it is most likely in use by another session", and does
not try another endpoint for the same reader. A pin mismatch is never reported
that way: it fails the handshake on the dialer's side.

**The bound.** The TLS handshake and the `authenticate` line must **both arrive
within 10 seconds** of the bridge accepting the connection, or the bridge closes
it. A session's own lifetime is unchanged: §6 applies exactly as on the local
endpoint.

**Test vectors.** [`tls-vectors.json`](tls-vectors.json) beside this document
holds SPKI bytes with their pins. Every implementation of the pin is tested
against it.

## 2. Envelope

Two frame types cross the wire.

A **request** (server → bridge):

- `id` (int, required) — correlation id chosen by the server; the matching
  response echoes it.
- `cmd` (string, required) — the command name (§5). An unknown name is **not** a
  framing fault: the bridge replies with an error response and the session
  continues.
- `params` (object, optional) — command parameters; defaults to `{}`.

A **response** (bridge → server):

- `id` (int, required) — the request's id.
- Either a **pending** frame or exactly **one** of `result` and `error`. A
  pending frame carries `pending`, an object `{ "reason": string, "seconds":
  number }`, and neither of the others: it says the bridge is still working on
  the request and will answer it within `seconds`, and it is not the answer — the
  final response for the same `id` follows it. A consumer moves its deadline for
  that request to the stated seconds plus its own slack, so the bridge's answer
  arrives before it gives up. `reason` is an open set; `awaitingPerson`, the
  bridge asking its person whether to allow the session (§3), is the one value.
  A pending frame for any other id than the one awaited is a protocol fault, as a
  mismatched response is. Otherwise exactly **one** of:
  - `result` — the command's result payload (shape per §5), or
  - `error` — an object `{ "message": string, "code"?: string, "data"?: object }`.
    `message` is for people. `code`, when present, is an `ErrorCode` a consumer
    may act on without parsing the message — `userIsTyping` and `listenFirst`,
    the refusals of the floor (§6.3), and `invalidGesture`, a key id the bridge
    refused before pressing anything (§5), and `declined`, the person at the
    reader not allowing the session (§3). `data` carries the details of that
    code as string values, and is empty for a code that has none:
    `invalidGesture`'s are `gesture` and `reason`, and `declined`'s is `by`,
    `person` when they refused and `timeout` when nobody answered. An absent `code` means an
    ordinary failure, as every error meant before codes existed. **`ErrorCode` is
    an open enum** (§4): a consumer that does not know a code treats the error as
    an ordinary failure and reports its message.

Fault handling, all of which keep the session alive once established (§3):

- Unknown `cmd` → error response.
- A malformed line, a non-object line, or params that fail validation → error
  response (the reference implementation raises `ValidationError`, reported as an
  error message).
- Extra, unrecognized object fields are **ignored**, so a newer peer may add
  fields without breaking an older one.

## 3. Handshake and session lifecycle

1. The server sends `hello` **first**. It is the only command accepted before the
   handshake completes; any other command pre-handshake ends the connection.
   Over TLS, the preamble of §1.1 comes before it. A bridge whose session is
   already held closes a second caller's connection at once (§1.1): over TLS
   before the handshake, and on the local endpoint before reading its `hello`.
2. `hello` params carry the server's `protocolVersion` and the requested capture
   `mode` (§4). The bridge requires `protocolVersion` to **equal** its own; a
   mismatch fails the handshake with an error response and the session ends.
   An optional `logLevel` (one of `debug`, `io`, `debugwarning`, `info` —
   NVDA's own valid logging levels) temporarily raises the reader's log
   verbosity for the session; omitted or absent leaves it unchanged. **This is
   a real, if temporary, change to the reader's own diagnostic logging, not a
   filter private to the capture file** — a logger only hands a record to any
   handler once it has decided to emit the record at all, so a bumped level
   is visible in the reader's own log too, for the session's duration. It is
   always restored at teardown, on every exit path.
   An optional `normalize` (boolean) asks the bridge to move the reader's own
   signals that a session **cannot capture** into the channel it can — on NVDA,
   turning `virtualBuffers.passThroughAudioIndication` off so a browse/focus mode
   change is **spoken** ("Focus mode") instead of played as a wave file. The
   membership test is narrow and a bridge must not exceed it: **a session may
   change a setting only if the change moves information between channels without
   adding or removing any.** Such a change cannot alter what the reader decided to
   report, only where the report is delivered, so a finding made under it is still
   a finding about the user's configuration; anything that changes what would have
   been said is refused however convenient. Omitted means **the mode's default**,
   which differs by mode and is the only honest default: `silent` normalises (the
   human hears no speech anyway, so nothing is taken from them), `live` does not
   (the human would hear words instead of the tone they chose, which is theirs to
   decide). Every key actually changed is disclosed in `normalized` below, and
   every one is a session-scoped override dropped at teardown — nothing is written
   to the reader's disk. Spec 0024.
   An optional `persona` (string) declares **what the agent is standing in for**
   this session — `user`, `validator` or `expert` (spec 0029) — and like `mode`
   it is fixed for the session's whole lifetime. The bridge records it (in its
   transcript, and wherever it tells the human that a session has begun) and may
   use it to decide what guidance to serve. **It is a plain string, not a closed
   enumeration, and a bridge MUST NOT reject a value it does not recognise** —
   see §4, which states the rule and why. Omitted or empty means the server did
   not declare one, which an older server will not; a bridge treats that exactly
   as it treats an unrecognised value.
   An optional `control` (`full` or `observe`, spec 0017) declares **whether the
   agent may move the machine** this session, fixed for its whole lifetime. Omitted
   means `full`. Unlike `persona` it is **parsed strictly**: a bridge MUST reject a
   value it does not know, because a gate that reads a typo as "permitted" is not a
   gate. In `observe` the bridge refuses every command whose handler declares it
   moves the reader (`pressGesture`, `typeText`, `setState`, `setConfig`,
   `setLogLevel`, `askUser`) and refuses a `hello` that also asks for `normalize:
   true` or a `logLevel`, since both change the reader's settings. A caller that
   asks for `observe` MUST check the echo in the result and treat anything but
   `observe` as a failed handshake: a bridge that predates the field ignores it.
   **A bridge may ask its person before `hello` acts.** It does so after the TLS
   preamble, so a caller that has not proved the password never reaches the
   person, and before anything the session would change — capture, silence, log
   level, normalisation — so a refused session leaves the reader as it was. It
   first sends a pending frame (§2) with reason `awaitingPerson` and the seconds
   the person has, then answers `hello` once they decide: with `HelloResult` when
   they allow it, or with an error, code `declined`, when they refuse or nobody
   answers in time, after which the session ends. A server MUST NOT dial another
   of the reader's endpoints after `declined`: the bridge answered, and so did the
   person. A bridge that does not ask sends no pending frame.
3. On success the bridge replies with `HelloResult`:
   - `protocolVersion` (int) — the bridge's version.
   - `reader` (object `{ name, version }`) — **which** screen reader answered
     (§6). The NVDA bridge sends `name = "nvda"`.
   - `features` (array of strings) — every feature this bridge serves in full
     (§4). A consumer keeps a name it does not know and uses it for nothing.
   - `machine` (object `{ platform, platformVersion, language, keyboardLayout }`,
     required) — where the reader runs. `platform` is the open enum `Platform`
     (`windows`, `macos`), and decides which key table `pressGesture` reads
     (§5). `platformVersion` is the operating system's own description of
     itself; `language` is the reader's language as a locale code (`pt_BR`);
     `keyboardLayout` is the active input layout's display name. **An empty
     string means this bridge cannot tell**, never a guess.
   - `mode` — the capture mode now in effect.
   - `synth` — the name of the reader's current speech synthesizer.
   - `logPath` — absolute path to this session's human-readable transcript
     (the bridge's own record of session events — gestures, speech, open/close).
     **A convenience, not a contract an agent should depend on** (spec 0021): it
     names an artifact for the *human at the reader*, on the reader's disk, and
     for a remote bridge that is a file the agent cannot open. An agent wanting
     its own complete record of what was said calls `getSpeech` with
     `sinceIndex: 0` — the ring is unbounded within a session, so that returns
     everything, at any point before `bye`. There is deliberately no
     `getTranscript`: transmitting the file would buy nothing that command does
     not already give, and the transcript's value is its capture-time timestamps,
     which only the bridge can write.
   - `bridgeVersion` (string, optional) — the BRIDGE add-on's own version, not
     the reader's. Absent from a build predating the field.
   - `control` (string, optional) — the control mode in effect, echoing what the
     bridge enforces rather than what was asked for. Absent from a build predating
     the field, which enforces none and is read as `full`.
   - `guidance` (object, optional) — **this reader's own written guidance for
     the persona this session declared**, in exactly the shape `getGuidance`
     answers with (`{ persona, recognised, text }`). Spec 0022 A.5.

     Sent in the handshake because the persona arrived in `HelloParams`, so the
     bridge already knows which document is wanted, and this reply was already
     being written: the document therefore costs **no additional round trip**,
     and connect stays one (spec 0025).

     `getGuidance` is unchanged and remains, for a re-read and for a bridge that
     would rather answer on demand. **A server that receives this field MUST NOT
     also call `getGuidance` for the same session**; one that does not receive it
     falls back to calling it, which is how a bridge predating this field keeps
     working. Both routes describe one document, so a bridge that sends this
     field MUST compose it the same way it composes `getGuidance`'s answer.

     Omitted means this bridge publishes no guidance of its own — a supported
     configuration, not a failure. A bridge that does not list the
     `query.guidance` feature (§4) MUST omit it.
   - `attended` (boolean, optional) — whether **a human is expected at the
     reader's machine**. The fact the machine's owner declared, carried as
     itself. `true` means someone is there and an agent should narrate; `false`
     means nobody is expected and round trips spent narrating are wasted;
     **omitted is a third answer** — this bridge does not say, which is an older
     build rather than a claim either way.

     A sibling of `silenceCap` and deliberately **not a member of it**:
     `silenceCap` answers whether the machine bounds the silence, and attendance
     is the fact that answer is derived from on the reader that has a cap at all.
     The two must be able to disagree — a bridge with no cap machinery still
     knows whether someone is sitting there, and today it must choose between
     claiming a cap it does not run and telling every session the room is empty.

     **A server that receives this field MUST NOT infer attendance from
     `silenceCap` instead.** One that does not receive it MAY infer it —
     `enabled: false` reading as unattended — which is how a bridge predating
     this field keeps working, and is a **compatibility path rather than the
     truth**. See §6.1.

     Read-only, like `silenceCap`: no command sets it, for the reason in §6.1.
   - `silenceCap` (object, optional) — whether the reader's **machine** bounds
     how long a `silent` session may leave its human unable to hear, and with
     what thresholds: `{ enabled, warnAfterSeconds, liftAfterSeconds }`. See
     §6.1. Omitted from a build predating the field, which a server MUST report
     as *unknown* rather than as either answer.

     A bridge that sends both MUST derive them from one source rather than one
     from the other; the NVDA bridge computes each from its `unattended` setting
     at the same point.
   - `normalized` (array, optional) — every setting this session actually moved
     between output channels, as `{ keyPath: [string], previous, current, why }`.
     **Empty or omitted means the session is driving the reader's own
     configuration untouched**, which is what an agent needs to know before it
     reports a finding; a non-empty list writes the asterisk down where a human
     reading the record will find it. A key already at the wanted value is **not**
     listed: what a session asked for and what it changed are two facts. `why` is
     a fixed string the bridge owns, for the human reading the transcript, and is
     never translated. See `normalize` in §3.
4. After a successful handshake the session is **tolerant**: a failing command
   yields an error response and the session keeps running. Only the conditions in
   §6 (teardown) end it.

## 4. Capture modes and features

**Capture mode** is chosen once, at `hello`, and fixes how speech is captured for
the whole session:

- `silent` — the reader's speech is intercepted *before* it reaches the
  synthesizer and captured there, so the user hears nothing. The real synth stays
  loaded and active throughout: nothing is swapped, renamed or terminated, so the
  reader and every add-on running inside it continue to see their configured
  synth, valid and in use. The bridge **must** lift the interception on every
  teardown path (§6). (The NVDA bridge does this at
  `speech.extensions.filter_speechSequence`; see spec 0008, which replaced an
  earlier design that swapped in a bundled spy synthesizer.)
- `live` — the real synth keeps speaking; speech is captured by observation.
  Ordering/timing is best-effort rather than exact.

**The trade-off has to be stated, because it has already caused one wrong
conclusion** (spec 0021): **`silent` buys deterministic capture and costs log
fidelity; `live` buys a faithful log and costs determinism.** Intercepting speech
before the synthesizer also means the reader never reaches its own "speaking"
log line, so a silent session's `getLog` holds far fewer records than the same
work done live — measured on NVDA, twenty seconds of identical browsing at `io`
gave 64 records live against 39 silent. An agent debugging *"why did it say the
wrong thing?"* may well want `live` for exactly that reason. A bridge that
suppresses speech **should** write one marker into the reader's own log when it
starts doing so and one when it stops, so a human reading that log later is not
baffled by a stretch with no speech in it.

A bridge may still offer a human-facing channel that is audible in `silent`
mode — see the `interact.announce` feature below. It bypasses the interception rather
than defeating it: the point of `silent` is that the *reader's* output is
captured, not that the machine is mute.

**Features** say which commands this bridge serves. A feature name is a
**group**, a dot, and the **feature**; the group is a heading and is never listed
on its own. Four groups: `input` acts on the computer as its user would;
`interact` is the agent and the person at the machine talking to each other;
`query` reads what the reader says, shows or knows, changing nothing; and
`controlScreenReader` changes the reader itself.

| Feature | Commands it covers |
|---|---|
| `input.keys` | `pressGesture` |
| `input.text` | `typeText` |
| `interact.announce` | `announce` |
| `interact.ask` | `askUser`, `waitForUserReply` |
| `interact.listen` | `listenToUser` |
| `query.speech` | `getSpeech`, `getLastSpeech`, `getNextSpeechIndex`, `waitForSpeech`, `waitForSpeechToFinish` |
| `query.braille` | `getBraille` |
| `query.focus` | `getFocusInfo` |
| `query.state` | `getState` |
| `query.config` | `getConfig` |
| `query.log` | `getLog`, `getLogPosition`, `waitForLog` |
| `query.page` | `getDocumentSnapshot` |
| `query.guidance` | `getGuidance` |
| `controlScreenReader.state` | `setState` |
| `controlScreenReader.config` | `setConfig` |
| `controlScreenReader.logLevel` | `setLogLevel` |

The table is published in `schema.json` as each command's `feature`, and `poe
gate-schema` fails when this table and the schema disagree.

Rules:

- **A bridge lists a feature only when it serves all of it**: every command the
  feature covers, and the meaning of every field that names it. **The server
  sends a command only to a bridge that listed its feature** — not listed, not
  sent — so a command whose feature is missing never reaches the wire.
- **Every feature is listed, including those every bridge has today.** "Every
  reader can" is a claim about readers not yet built.
- **The NVDA bridge lists all sixteen.** The VoiceOver bridge lists seven:
  `input.keys`, `input.text`, `interact.announce`, `interact.ask`,
  `query.speech`, `query.focus` and `query.guidance`.
- **`query.guidance` also covers `HelloResult.guidance`** (§3), and is the one
  feature that gates something other than a command an agent calls: the bridge
  is the only party that can write down what a persona's vocabulary is on its
  own reader, since those are keystrokes on one platform and touch gestures on
  another. A bridge with nothing reader-specific to say does not list it, and
  the agent falls back on the server's documents alone.
- **A bridge must not reject an unrecognised `persona`** (§3). The set of
  personas is defined by the server (spec 0029) and can grow; if adding one
  could fail a handshake, adding one would mean a synchronised release across
  every bridge that exists. A bridge that does not know a persona serves
  whatever it would serve generally and says that it did not recognise it —
  degrade, never error. This is also why the field crosses the wire as a plain
  string. `getGuidance`'s `recognised` is where a bridge says so out loud.
- `hello`, `ping`, `echo`, and `bye` are lifecycle and diagnostic commands and
  belong to no feature; they are always available once the session permits them
  (§3), and version 1 gains no fifth.

**Open and closed enums.** An enum is **open** when every consumer must keep a
value it does not know. Three are, all flowing from a bridge to the server, and
the schema marks each with `x-open`:

| Enum | Why it grows | What a consumer does with an unknown value |
|---|---|---|
| `Feature` | The contract grows by naming new features. | Keeps it; it enables nothing the consumer knows. |
| `Platform` | A bridge on a new operating system. | Keeps it, and reports it as the bridge sent it. |
| `ErrorCode` | A refusal may gain a reason. | Treats the error as ordinary and reports its message. |

**Every other enum is closed** and gains no value in version 1: a new value in a
request enum would be rejected by an older bridge's validator.

**Growing version 1.** What may be added without a version bump, and how each
addition stays safe for a peer released before it:

- **A new command names a feature the baseline (§8) does not have**, in an
  existing group (`query.navigator`) or a new one. An older bridge never lists
  it, so the server never sends the command.
- **A new request field an older bridge would get wrong names a feature too**,
  the one it extends plus one more segment (`input.keys.hold`), and the schema
  marks it `x-requires`. The server sends the field only to a bridge that listed
  that name.
- **A new field safe to ignore needs no name**, and the schema marks it
  `x-ignorable`.
- **A new result field must be safe to ignore**, because the server that would
  read it may already be released. A result an older server would misread goes
  behind a named request field, so a bridge sends it only to a server that
  asked, or it is version 2.

## 5. Commands

Every command's `params` and `result` shapes are defined in
[`schema.json`](schema.json) under `commands.<name>`. A `null` `params` there
means the command takes no parameters. Summary:

- `hello` — handshake (§3).
- `ping` → `{ ok: true, suppressing?, conversation? }` — liveness; see §6.
  `suppressing` is §6.1's; `conversation` is the floor's state (§6.3), absent
  from a bridge that does not list `interact.listen`. A server can follow the conversation from
  the heartbeat it already sends, with no extra round trip and nothing pushed.
- `echo` `{ payload }` → `{ payload }` — returns the payload unchanged, for any
  JSON value; a whole-stack round-trip check.
- `pressGesture` `{ gestures: [string], graceMs?, announce? }` → `{ pressed:
  [{ gesture, speechFrom, speechTo }], speech: [SpeechEntry], speechFrom,
  speechTo, state? }` — press the given key ids in order, blocking until each is
  processed, then report what was said. **Key ids are written in the contract's
  notation**, published in `schema.json` under `keyNotation` and parsed by
  `parse_gesture` in `protocol.py`:
  - **An id is tokens joined by `+`, pressed together**: every modifier held,
    then the remaining keys pressed together, then all released in reverse —
    `control+pageUp`, `sr+f7`, `leftArrow+rightArrow`. **The list is a
    sequence**: a layered command is two entries. Case does not matter, there
    are no spaces, and the `+` key is written `plus`.
  - **Keys are named as the platform's own documentation names them**, from the
    table for the bridge's `machine.platform` (§3). A name is accepted only if
    that table lists it; synonyms are listed, never guessed. `delete` follows
    each platform: on Windows it erases forward, and on macOS it is the key
    Apple calls Delete, which erases backward, with `forwardDelete` for the
    other. A name another platform's table corrects is refused with the
    correction (`backspace` on macOS names `delete`).
  - **A single character names the key that produces it on the active layout**,
    with Shift added when the layout needs it.
  - **`sr` is the screen reader's own key on every reader**, resolved by the
    bridge against that machine — Insert, Extended Insert or Caps Lock on NVDA;
    Control-Option, Caps Lock, or either on VoiceOver — so the same id means the
    same act on two machines whose keys differ. A reader also accepts its own
    name for that key (`nvda` on NVDA, `vo` on VoiceOver, published as
    `keyNotation.readerKeyAliases`) and refuses another reader's. A bridge that
    cannot resolve its key **fails by name and presses nothing**.
  - **There is no source prefix.** Every id is keys; `kb:` is refused with the
    correction to drop it.
  - **The whole list is checked before the first press**, so a mistake in the
    third id does not leave the first two pressed. A refused id is an error with
    code `invalidGesture` and `data` `{ gesture, reason }` (§2). The reasons are
    `malformed`, `sourcePrefix`, `modifierAfterKey`, `repeated`, `notOnPlatform`,
    `otherReader` and `unknownName`, which the parser decides, and
    `unreachableCharacter` and `readerKeyUnresolved`, which only the bridge can,
    since it alone knows the active layout and the reader's key. The server
    never parses an id.
  - `graceMs` (default **100**, `0` to opt out) is the **grace window** of §7.3:
    after each gesture the bridge waits up to that long for the speech it
    caused, and returns as soon as any arrives.
  - `announce` is spoken to the **human at the reader** before the first gesture
    is dispatched, on the same side channel as `announce` — audible even in a
    silent session. Empty means say nothing.
  - Each entry in `pressed` carries the half-open span `[speechFrom, speechTo)`
    the ring stood at either side of **that** key's dispatch, so a batch stays
    observable and a **silent key is visible rather than inferred** (an empty
    span). Attribution is by dispatch-time coordinate, **not causation**: speech
    caused by gesture *n* can land after gesture *n+1* went out and is then
    credited to *n+1*.
  - `state` is `getState`'s four fields sampled at the close of the last window.
    Deliberately **not** focus information: see §7.3.
- `typeText` `{ text, graceMs?, announce? }` → `{ typed, speech: [SpeechEntry],
  speechFrom, speechTo, state? }` — insert literal text at whatever
  currently holds system focus, layout-independent Unicode injection rather
  than a sequence of key commands. `text` is opaque content, routed without
  interpretation exactly as a gesture id is; it does **not** interpret control
  characters, newlines or Enter, and does not submit anything — compose that
  from `typeText` and `pressGesture`. Mutates the reader's machine the same way
  `pressGesture` does. `typed` is the length of what was **sent**, never the
  text — this is exactly how a secret is entered. `graceMs` defaults to **0**
  here: with "speak typed characters" on, typing emits one utterance per
  character and none is worth waiting for.
- `getSpeech` `{ sinceIndex }` → `{ entries: [{ text, index, logPosition,
  emittedAt }],
  fromIndex, toIndex }` — captured speech since an index (§7). **One entry per
  utterance**, not a joined string (spec 0021): a blob has nowhere to put a
  per-utterance coordinate, and the join cannot be recovered by the caller, since
  entries that render empty are omitted while `fromIndex`/`toIndex` span the whole
  range — so entry *i* is **not** at index `fromIndex + i`. Each entry therefore
  carries its own `index`, and `logPosition`, the journal position it was captured
  at (see `getLog`'s `sincePosition`), and `emittedAt` (§7.1).
- `getLastSpeech` → `{ text, index, logPosition, emittedAt }`. `emittedAt` is
  empty for the sentinel returned when nothing has been said.
- `getNextSpeechIndex` → `{ index }` — the index the next captured speech will
  occupy.
- `waitForSpeech` `{ text, afterIndex?, timeout? }` → `{ found, index, text,
  logPosition, emittedAt }`. On a miss `logPosition` is the journal's *current*
  position, so it is still a usable "from here" mark — the same convention
  `index` follows. `emittedAt` is **empty on a miss**, deliberately: nothing was
  emitted, and reporting the current instant would read as a match that happened.
- `waitForSpeechToFinish` `{ timeout? }` → `{ finished }`.
- `getBraille` `{ sinceIndex }` → `{ entries: [{ text, index, logPosition,
  emittedAt }],
  fromIndex, toIndex }` — the same entry shape as `getSpeech`, for the same
  reason. It matters more here: this is the only braille fetch, so it is the sole
  route to a braille update's coordinate.
- `getFocusInfo` → `{ name, role, states, value, appModule }` — the focus
  object. `role`/`states` strings are reader-specific and pass through opaquely.
- `getState` → `{ browseMode, speechMode, sleepMode, inputHelp }` — queryable
  state that a reader may signal by sound rather than words; diff two snapshots
  across a gesture to assert a toggle. Values are reader-specific.
- `setState` `{ browseMode? }` → `{ state, changed: [string] }` — **arrive at** a
  mode rather than toggle towards one. Every field is optional: the ones present
  are set, the ones absent are untouched. It answers with the same four fields
  `getState` reports, sampled **after** the write, plus `changed` naming the
  fields this call actually moved — an empty `changed` means the reader was
  already in the asked-for state, which is a success and a different fact from a
  failed write (that is an error response naming the obstacle).
  **The set-domain is narrower than the get-domain**, and a bridge must not
  quietly widen it. `browseMode: "none"` is reportable and **not settable**: it
  means the focus has no browsable document, which cannot be created by asking
  for it, and it is refused before anything is attempted. Even `"browse"` and
  `"focus"` fail when the focused object is not a browsable document, and that
  failure **must name that reason in those terms** rather than return a bare
  error or a silent no-op. A mode a bridge reports but does not let a session set
  — the NVDA bridge withholds `speechMode`, `sleepMode` and `inputHelp` — must be
  **refused by name with a reason**, never accepted and ignored: an ignored field
  comes back as `changed: []`, which already means something else.
  Setting a mode the reader is **already in must do nothing at all** — no script,
  no earcon, no utterance — so an agent can restate a precondition on every step
  without making the human at the reader listen to a tone each time. The
  compare-and-set happens **inside the reader**, so no window exists between the
  read and the write. Spec 0033.
- `getConfig` `{ keyPath: [string] }` → `{ value }` — read a reader config value;
  `keyPath` is an opaque path into the reader's config tree.
- `setConfig` `{ keyPath: [string], value }` → `{ value }` — write one.
- `announce` `{ text }` → `{ ok: true }` — speak `text` to the **human** at the
  reader. A bridge→human hint channel, not agent-facing data: it is audible even
  in `silent` mode (§4), which is its whole purpose, because that is the mode in
  which the person can otherwise hear nothing. The bridge acknowledges that it
  spoke, never that anyone listened.
- `askUser` `{ prompt }` → `{ ticket }` — put a question to the human and
  return at once; `waitForUserReply` `{ ticket, timeout? }` → `{ answered, text }`
  polls for the answer. `text` is what the person sent, and is empty when they
  acknowledged without words. On a bridge listing `interact.listen`, an answer sent as a
  message is also queued for `listenToUser`, and a `waitForUserReply` that
  returns it marks it read.
- `listenToUser` → `{ state, messages: [{ text, cancelled, sentAt, replyTo?,
  focusNote? }] }` — every message the person queued, oldest first, each marked
  read by this call; `state` is the conversation state **after** it (§6.3).
  `cancelled` is true when the person opened the message dialog and sent
  nothing, and `text` is then empty. `sentAt` is on `emittedAt`'s clock (§7.1),
  so a message can be placed among speech entries. `replyTo` is the `askUser`
  ticket a message answered. `focusNote` is present only when focus did not
  return, after the dialog, to where it was before, and names both places:
  losing focus can close a menu or commit an edit, so the agent should blame the
  dialog and look again rather than blame the application.

  **It never blocks.** While the person is typing it answers
  `{ state: "typing", messages: [] }` at once. A bridge serves one request at a
  time, so a held request would block every other; waiting for the person is the
  server's job.
- `bye` → `{ ok: true }` — the server asks to end the session (§6).
- `getLog` `{ sincePosition?, lastSeconds?, commandId?, windows?, minLevel?,
  contains?, exclude?, fields?, maxEntries? }` → `{ text, entries, matched,
  truncated, nextPosition, fromCommandId?, toCommandId?, capturedAtLevel }` —
  return a filtered, formatted slice of the reader's diagnostic log (specs 0020,
  0021).

  There are **three mutually exclusive anchors**, resolved in this order:
  `sincePosition`, then `lastSeconds`, then `commandId`/`windows`. Supplying more
  than one is an **error** rather than a precedence puzzle.

  - `sincePosition` reads forward from a mark the caller holds — taken with
    `getLogPosition`, carried over from a previous call's `nextPosition`, or read
    off a speech or braille entry's `logPosition`. **Reading never consumes**, so
    re-issuing the same position with a different filter returns the same records
    re-filtered. This is the anchor for observing rather than acting: watching a
    human drive the reader issues no commands, so the command anchor has nothing
    to anchor on. A `sincePosition` below the ring's oldest surviving record
    reports `truncated: true`, which is how a poll loop learns it fell behind — a
    real possibility at `io`, where ten thousand records is a minute or two.
  - `lastSeconds` reads back from now, for "that just happened" when no mark was
    taken beforehand.
  - `commandId`/`windows` is the command anchor, and the default. Anchored by
    request id (defaults to the most recently marked command); `windows` counts
    back from the anchor.

  `windows` belongs to the command anchor and is **rejected** alongside either of
  the other two, for the same reason an unknown field name is: the other anchors
  already say how far back to read, so accepting `windows` there would answer a
  different question from the one asked and give the caller no way to tell.

  `nextPosition` is always returned: pass it back as `sincePosition` to continue
  the tail with no gap and no repeat. `fromCommandId`/`toCommandId` are **absent**
  for a position or time anchor, because such a read spans whatever commands fall
  in it and is attributable to none.

  Filters compose: `minLevel` drops records below a level,
  `contains` keeps only matching messages, `exclude` drops matching modules or
  messages, all case-insensitive. `fields` projects which columns to render
  (default: time, level, module, message); an unknown field name or level is
  **rejected**, never silently dropped, so a typo cannot return a slice that
  merely looks filtered.

  **A command's span runs from when it was dispatched until the NEXT command was
  dispatched** (spec 0021), so the timeline is fully partitioned and every record
  belongs to exactly one command. That is what makes `windows: 1` mean something:
  the work a command *caused* arrives after its handler returned — measured live
  on NVDA, `speech.speak` landed one millisecond past the old end mark — and under
  this model it is attributed to the command that caused it rather than falling
  into a gap. **Attribution is by most-recent-command, not by causation**: think
  for thirty seconds after a keypress and those thirty seconds land in that
  keypress's span. Spans are adjacent, so `windows` > 1 is simply one continuous
  range. Bounded by `maxEntries` (default 200); reports `matched` (before the
  cap), `truncated` (when capped or the range aged out of the ring), and
  `capturedAtLevel` (the floor in force for the span — an empty slice at
  `capturedAtLevel: "info"` with `minLevel: "debug"` means the records were never
  emitted, not that none exist). `capturedAtLevel` is **exact** for a command
  anchor, since `setLogLevel` is itself a command and opens a new span, but
  **approximate** for a position or time anchor, which may straddle one and then
  reports the level currently in force. Over several command spans it reports the
  **oldest** one's floor, so it never claims to have captured more than the
  earliest part of the range did. Every marked command has a span, including one
  that **failed** — "show me the log for the command that just errored" is the
  case this exists for. `getLog` itself does not mark, so a read can never become
  its own anchor, nor close the span it is reading.
- `getLogPosition` → `{ position, time }` — mark the journal at this instant and
  return the mark: `position` is the current append position, `time` is wall
  clock, for lining a mark up against the session transcript or a human's account
  of when something happened. Returns **no records**: paying for a slice to learn
  a single integer defeats the purpose of marking the moment you begin observing.
  It is `getNextSpeechIndex` for the log, and separate from `getLog` for the same
  reason that one is separate from `getSpeech`.
- `waitForLog` `{ timeout?, minLevel?, contains? }` → `{ found, position, text }`
  — block until a matching record is journalled, or the timeout elapses. **Pull,
  not push**: the agent asks and waits; nothing in this protocol tails or streams
  unasked. Only records journalled **after the call begins** can match, so an
  error from earlier in the session never satisfies "wait for the next error".
  Not matching is `found: false`, **not an error** — `waitForSpeech`'s manners,
  for the same reason: a wait that expires is an ordinary outcome an agent
  branches on, and it is also how "nothing went wrong in that interval" is
  asserted. `position` is one past the match, so it feeds straight back in as
  `getLog`'s `sincePosition` and reads what followed the trigger without
  repeating the trigger itself; on a miss it is the journal's current position,
  still a usable mark.
- `setLogLevel` `{ level }` → `{ level, previous }` — raise or lower the
  reader's diagnostic logging floor for the rest of the session. Forwards only:
  Python's logging decides at the *logger* whether a record exists, so a level
  that was never emitted cannot be recovered. Downwards is free. This is a real
  (if temporary) change to the reader; the level is restored at teardown on every
  exit path (spec 0020, superseding 0009's hello-only level change).
  Only `debug`, `io`, `debugwarning` and `info` may be **set** — the same four
  `hello`'s `logLevel` accepts. `warning` and `error` exist in `LogLevel` as
  `getLog` `minLevel` filters, where they are the common case; setting the
  reader's own floor to either would silence warnings in the **user's** nvda.log
  for the rest of the session, so both commands reject them.

- `getGuidance` → `{ persona, recognised, text }` — the bridge's own written
  guidance for **this session's persona** (§3, spec 0029): what the ordinary
  vocabulary is on this reader, and which of its commands fall outside it.

  **Takes no parameters.** The persona was fixed at `hello`, and this answers for
  it and for nothing else. A `persona` argument would let an agent fetch one
  stance's instructions from a session standing in another, which quietly undoes
  what the declaration is for, and it would raise a question about what happens
  when the two disagree.

  `recognised` is `false` when the bridge had no persona-specific instruction for
  the declared value — a newer server's fourth persona meeting an older bridge.
  That is a real answer and the text is still worth having, because most of what
  an agent needs here (the ordinary vocabulary, the desktop's own keys, the
  reader's reading commands) does not vary by stance. Silence would instead leave
  the agent believing it had been instructed when it had not.

  `text` is **opaque markdown**, composed by the bridge as one document: the
  server transports and frames it and never parses it. That is what lets a bridge
  author write for their own reader without negotiating a schema — and it is why
  there is no second call and no structure to reassemble. A server **should**
  state, in whatever it wraps around the text, that the stance itself is
  normative and the bridge instantiates it: a bridge may name its reader's escape
  hatches and the commands that constitute them; it may not redefine what a
  persona is for or what counts as success.

- `getDocumentSnapshot` `{ fromLine?, maxLines?, maxChars? }` → `{ hasDocument,
  capturedAt, title, lines: [{ line, text }], fromLine, toLine, truncatedBy }` —
  the whole document the reader is showing, as the flat lines a user arrows
  through (spec 0026).

  **The ordinary call carries no parameters and returns the entire document.**
  Reading a page a line at a time costs one round trip per line, and a snapshot
  that were bounded by default would be incomplete by default — an agent would
  read the first screenful of a long page and believe it had the page.

  `lines` is the reader's own **presentation**, not its text: a heading carries
  its level, a link says it is one, a radio button says whether it is checked,
  in the reader's words and under the user's own verbosity settings. It is the
  same flat text the person at the reader reads — the delivery differs, the
  substance does not. A bridge **must not** render this by moving the user's
  reading position, and **must not** produce speech doing it: this is an
  observation, and it must leave the reader exactly where it found it.

  `capturedAt` is wall clock in §7.1's format. **A snapshot is one instant.**
  Whatever the document did afterwards is not in it, and nothing in the shape
  can say whether it did anything; the way to see change is to take another
  snapshot and compare.

  `fromLine` / `maxLines` / `maxChars` bound the read; `0` (or absent) means no
  limit. They carry a cost the shape cannot express: **two calls are two
  moments.** A document that changes between them yields a reading stitched from
  states that never coexisted, and only the unbounded call returns a coherent
  picture. `line` ordinals stay **absolute** so a coordinate read from one call
  is usable in the next.

  `truncatedBy` is `"none"`, `"maxLines"` or `"maxChars"` — a closed set with no
  null, for §5's `browseMode` reason: "nothing was truncated" is one of the
  answers, so it is a member and not a missing field. A document that ends
  exactly on a bound reports `"none"`: the bound coincided, it did not bite.

  `hasDocument: false` means the focus is in nothing this reader renders as a
  flat document — a dialog, a native application, the desktop. **A real answer,
  not an empty document and not an error**: the other fields are empty and
  `capturedAt` is still set, because the bridge looked, at a time, and found
  nothing.

Reader-specific vocabulary — gesture ids, roles, states, config key paths, state
values — is **opaque payload**: the server routes it without interpreting it, and
only the agent (which knows the reader) and the bridge understand it.

## 6. Liveness and teardown

The bridge runs two independent watchdogs while a session is established:

- **Heartbeat** — proves the server process is alive. Any message resets it,
  including `ping`.
- **Command inactivity** — proves the agent is still working. Only a real command
  resets it; `ping` deliberately does **not**, so a keepalive cannot mask an
  abandoned session.

A session ends on any of: `bye`, the peer closing the connection (EOF), either
watchdog firing, or an out-of-order pre-handshake command (§3).

On **every** teardown path the bridge must run its restoration: in `silent` mode
that means lifting the speech interception, so the reader speaks again. A crashed
or disconnected server must never leave the reader mute — this is the contract's
single most important invariant, and a bridge should arrange its interception so
that losing the bridge *itself* lifts it. (The NVDA bridge gets this from NVDA
holding extension-point handlers weakly: if the add-on dies, the filter drops
with it.)

### 6.1 The silence cap — a bound on how long the human cannot hear

The two watchdogs above both fire on **absence**, and neither answers the
question the person sitting at the reader is actually asking. A `silent` session
suppresses everything the reader would have said, so for as long as it holds,
that person **cannot hear their own computer**. A bridge MAY therefore run a
third watchdog measuring one quantity:

> Time since the human last heard their own machine.

**What resets it is only sound the human actually hears** — for the NVDA bridge,
the session start cue, `announce` and `askUser`, which is exactly the set of
things that reach the synthesizer past the suppression. `pressGesture`,
`typeText`, `getSpeech`, `getState`, `waitForSpeech` and `ping` reset **nothing**,
however many of them there are and however fast: an agent that has pressed four
hundred keys in ninety seconds has told the human nothing.

At `warnAfterSeconds` the reader speaks a warning to its human. At
`liftAfterSeconds` it **stops suppressing** — and this is not the same as ending
capture:

| state | words reach the human | words reach the agent |
|---|---|---|
| suppressing | no | **yes** |
| passing through (after a lift) | **yes** | **yes** |

`getSpeech` returns the same entries, with the same indices and the same
timestamps, across the transition. The lift costs the agent its silence, not its
evidence. The session is **not** torn down: that remains the human's own decision,
through whatever panic gesture the reader binds.

Four rules bind a bridge that implements this:

1. **The thresholds are readable but never settable over the wire.** There is no
   command that changes them, and there must not be: an agent that could raise
   its own ceiling does not have one.
2. **Whether the cap runs at all is a property of the MACHINE**, configured on the
   reader's side. A machine declared *unattended* — an accessibility run on a CI
   box with nobody in the room — reports `enabled: false`, and the cap never
   fires there, because un-muting a session nobody is listening to is damage
   rather than a safeguard. A bridge MUST default to *attended*: a machine nobody
   has configured is not one that may be assumed empty.
3. **Nothing is pushed.** A lift arrives as no error, no exception and no field on
   an unrelated result. An agent that never looks carries on working correctly and
   simply does not know the room got loud; the mechanism exists for the human, and
   the human is served either way. An agent that *does* want to know reads
   `PingResult.suppressing`, which reports whether words are being withheld right
   now.
4. **A lifted session may go quiet again**, on a fresh window of the same length,
   and each re-suppression is audibly marked. So exposure stays bounded no matter
   how many times a session re-arms.

A bridge that omits `silenceCap` from `HelloResult` makes no claim either way, and
a server MUST NOT report that as "no cap": the honest reading is that this bridge
does not say, which for a well-behaved agent means narrating anyway.

### 6.2 Attendance is declared, not derived

`enabled: false` means **this machine does not bound its silences**. It does not
mean the room is empty, and a server MUST NOT read it as if it did when
`attended` (§3) is present.

The two coincide on the NVDA bridge today, where one setting feeds both. They
come apart on any reader whose cap can be off for a reason of its own: a user who
finds the lift disruptive and turns the cap off while sitting right there, or a
bridge with no cap machinery at all. **The direction of the error is why this is
specified rather than left to inference.** Reading an attended machine as
unattended tells a well-behaved agent to stop narrating to a person who cannot
see the screen — the same harm §6.1 exists to prevent, reached from the other
end. Reading it the other way costs round trips.

Attendance is **read-only for the same reason the cap is**: an agent that could
declare the room empty could switch off its own obligation to narrate.

### 6.3 The floor — the person can speak first

A bridge that lists `interact.listen` lets the person at the reader stop the agent
and tell it something at any moment, without ending the session (spec 0058). It
holds one **conversation state**:

| State | Meaning | Any non-exempt command returns |
|---|---|---|
| `idle` | Nothing pending. | its normal result |
| `typing` | The person's message dialog is open. | error, `code` `userIsTyping` |
| `sent` | At least one message is unread. | error, `code` `listenFirst` |

The refusal's `message` names `listenToUser` in words for whoever reads it; the
`code` is what a consumer acts on.

**Exempt, and always answered:** `ping` (refusing the heartbeat would end the
session), `bye` (leaving is always possible), `listenToUser` (the way out of
`sent`), and `waitForUserReply` (an agent waiting for an answer is already
listening). Reading the queue — with `listenToUser`, or a `waitForUserReply` that
returns the message — returns the state to `idle`.

**The floor is not instantaneous.** A command already executing when the person
takes the floor completes; the refusal applies from the next command, and a
multi-step command stops before its next step.

While the dialog is open the bridge makes sure the person can hear: it lifts
suppression as `askUser` does, and re-suppresses afterwards, marked audibly as
§6.1 rule 4 requires. Nothing spoken while the dialog is open is captured, so an
agent never reads the person's drafts as the application's speech. The
inactivity watchdog does not run while the person is typing, and `listenToUser`
resets it as an ordinary command does, so an agent that only waits for the
person is not abandoned. `ping` still resets nothing.

## 7. Index semantics

Captured speech and braille each form an append-only log with **monotonically
increasing integer indices**.

- Ranges are **half-open**: `getSpeech`/`getBraille` return
  `[fromIndex, toIndex)`, i.e. `fromIndex` inclusive, `toIndex` exclusive, so
  `toIndex` is exactly the `sinceIndex` to pass next with no overlap or gap.
- The range is not the entry count. Items that render empty are **omitted from
  `entries`** while `fromIndex`/`toIndex` still span the whole range requested, so
  `len(entries)` ≠ `toIndex - fromIndex` and entry *i* is not at index
  `fromIndex + i`. Each entry carries its own `index` for exactly that reason.
- The speech and braille rings are **unbounded within a session**: nothing ages
  out of them while the session lives, so `getSpeech { sinceIndex: 0 }` returns
  everything that was said, at any point before `bye`. The log journal is the only
  one of the three session records that is a bounded ring.

### 7.1 `emittedAt` — when, not merely in what order

Every captured entry carries `emittedAt`: wall clock at the moment the reader
**emitted** it, formatted `YYYY-MM-DD HH:MM:SS.mmm`. That is the same shape
`getLogPosition` returns and the same shape the bridge's own session transcript
writes, so a stamp can be pasted straight into a search of either, or of the
reader's own log.

It exists because `logPosition` answers *in what order* and nothing answers *how
long*. Recovering a clock from a journal position costs a `getLog` round trip per
entry, and in a silent session the journal holds no speech record to land on at
all — the coordinate points at the surrounding events, which is what it was
designed for, but there is no timestamp to borrow. Two `emittedAt` values
subtract, which is what an assertion of the form "X happened promptly after Y"
needs.

**Emitted is not heard.** A bridge captures before the synthesizer speaks — for
NVDA, at the point the sequence is queued in live mode and inside `speak()` in
silent mode. Neither is audio, so an utterance queued behind a longer one can be
seconds from audible.

**Measured, so the size of that gap is not left to imagination.** NVDA 2026.1.1,
`ibmeci`, live mode, a say-all over a document of numbered lines, cut with a
keystroke at a known instant. At the moment of the cut the bridge had captured
through **line 16**, while the listener was part-way through hearing **line 14** —
a line emitted 5.4 s earlier. The lead is steady rather than growing (both sides
run at ~1.8 s per line, so it is a fixed lookahead: NVDA keeps lines in flight and
the synthesizer's own buffer adds more), and it is worth stating as a number
because it is much larger than the word "queued" suggests: **an agent reading
captured speech is routinely holding two to three utterances, around five
seconds, that the human at the machine has not heard yet.**

Two consequences follow, and neither is a defect to be fixed here. A tool that
reports speech has *settled* is reporting about arrival, not about audio, and
cannot honestly claim otherwise. And an agent that narrates to a human and then
acts immediately is acting ahead of its own narration — the human's objection,
when it comes, is a reaction to something several seconds stale.

This makes `emittedAt` the right number for *did the
application respond promptly* (synthesizer queueing belongs to the synthesizer
and would be noise in that figure) and the wrong number for *when did a person
hear it*, which this protocol does not answer.

The field is **optional**: a bridge that does not supply it omits it, and a
consumer must treat an absent or empty value as "no instant was recorded" rather
than as an epoch. The value is empty, never `0`-as-a-date, wherever nothing was
emitted — the speech ring's sentinel entry, and a `waitForSpeech` miss.

### 7.2 Coordinates

- A **journal position** (`logPosition`, `sincePosition`, `nextPosition`) is a
  different coordinate space from an index, and the two are never
  interchangeable: an index addresses the speech or braille ring, a position
  addresses the log journal. `logPosition` exists precisely to join them.
- `getNextSpeechIndex` returns the index the next captured item will take, so a
  test can note "now", act, then read only what its action produced. Since §7.3
  it is **no longer part of the ordinary loop** — `pressGesture` and `typeText`
  take their own bookmarks — but it remains the only way to mark a moment when
  the **agent is not the one acting**: a human driving while the agent watches.
- `waitForSpeech` blocks until a matching item appears or `timeout` seconds
  elapse; `found` says which. `afterIndex` restricts the match to items at or
  after that index.
- `waitForSpeechToFinish` blocks until speech settles or `timeout` elapses. It
  is **not the step after every action** — see §7.3, which measured that in that
  role it observes nothing at all. What is left for it is a **long deliberate
  announcement** or a say-all, where the question really is "is it still going?"
- All timeouts are in **seconds** (number; defaults live in `schema.json`).
- **Every default lives in `schema.json`**, not only the timeouts: a property
  that is absent from an object's `required` list carries a `default`
  annotation saying what its absence means. They are annotations, so a JSON
  Schema validator ignores them — they are there because a binding author reads
  this contract instead of anybody's source, and `graceMs` being 100 is part of
  the shape they have to reproduce.

### 7.3 The grace window — what a result may claim

`pressGesture` and `typeText` wait `graceMs` after dispatching and report the
speech that arrived. The contract that makes that safe is one sentence:

> **A result says what had arrived by a stated instant, and where to resume. It
> never says that is all there is.**

So there is **no `complete` and no `finished`** on either result, and there will
not be one: an empty `speech` list means *nothing had arrived by then*, which is
a fact, not *nothing happened*, which would be a claim no bridge can support.
A caller that reads an empty list waits a little and reads again from
`speechTo`, or calls `waitForSpeech` for a specific phrase.

The window replaces a **different question**, and the difference is the whole
point. `waitForSpeechToFinish` asks *has speech stopped?* — unanswerable at the
moment it is asked, because silence before speech starts and silence after it
ends are the same observable. The grace window asks *has speech started?*, which
is answerable at a known instant with no claim beyond what was seen.

The default of 100 ms is a **heuristic, not a constant to trust**. It was chosen
against a single measurement — one machine, one synthesizer, one reader version:
speech was produced ~124 ms after a keystroke while an agent's round trip cost
~2.6 s, so the window costs ~4% of a trip already being paid. A slower machine or
a heavier document moves that, which is why `graceMs` is a parameter.

**Slow effects still cost a second call.** A window opening, a page loading, a
dialog appearing — none of those land inside the grace, by design; collapsing
them would need an "await this phrase" parameter whose failure answer would
conflate *not yet*, *worded differently* and *never*.

**`state`, and why not focus.** The snapshot is `getState`'s four mode fields and
never focus information. A browse/focus toggle is synchronous with the script
that performed it and is already complete when the window closes — and it is the
one thing a silent session cannot hear. Focus movement is asynchronous, so a
sample taken now reports the place the user **left**, confidently and wrongly, in
exactly the case a caller cares about. Speech remains the observable for "did the
effect land".

## 8. Versioning policy

- Compatibility is decided by **exact `protocolVersion` equality** at `hello`
  (§3). There is no negotiation.
- Three forward-compatibility rules soften that: unknown **object fields** are
  ignored (§2), an unknown value of an **open enum** is kept (§4), and an
  addition made under §4's growth rules is one a released peer never sees or
  safely ignores.
- **Version 1 is frozen at `specs/wire/v1/baseline.json`**, a committed copy of
  `schema.json` as last released. Against it, a change may only add, and never:
  remove or rename a command, a `$defs` type, a property or a feature; move a
  command to a different feature; change a property's type; make an optional
  property required, or add a required one; add, remove or change a default;
  remove a value from an enum, or add one to a closed enum; set
  `additionalProperties` to anything but `true`. Every property added after the
  baseline has a default and declares `x-ignorable` or `x-requires`, and every
  command added after it names a feature the baseline lacks. `poe gate-freeze`
  checks all of it.
- **Only a release moves the baseline**: the PR that bumps a component's version
  runs `uv run poe freeze-wire`, which copies `schema.json` over it. Until
  `0.1.0` is tagged, a hand edit needs the maintainer's approval in
  conversation; after it, none.
- **Anything the freeze forbids is version 2**, in a new `specs/wire/v2/`. The
  server keeps a list of the versions it accepts, so a version-2 server keeps 1
  for as long as released bridges speak it.

**Amendments made in place before the freeze**, newest first. Until 0.1.0 is
tagged one more may be made with the maintainer's approval in conversation
([`shared/AGENTS.md`](../../../shared/AGENTS.md)), and each rewrites the baseline.

- **2026-12-05** — the pending frame (§2) and `ErrorCode.declined` (§2, §3), for
  a bridge that asks its person before a session starts (spec 0063). An older
  server cannot read a pending frame, so this one is not compatible with
  0.1.0-alpha.2, by the maintainer's decision; `PROTOCOL_VERSION` stays 1.

- **2026-12-04** — the last in-place amendment, made before the first release
  (specs 0060 and 0061). `HelloResult.capabilities` is replaced by `features`
  (§4), and `Capability` leaves the contract; `HelloResult.machine` is added
  (§3); `pressGesture`'s ids move from each reader's own notation to the
  contract's (§5); `ErrorInfo.data` and `ErrorCode.invalidGesture` are added
  (§2); `Feature`, `Platform` and `ErrorCode` are declared open (§4). The
  baseline is written from the result.

- **2026-08-29** — §1 rewritten around the **local endpoint** (spec 0044): the
  named pipe becomes one host's spelling of it, POSIX gets the Unix-socket
  resolution rule and the listener's obligations that go with a file that
  outlives its process. **No frame, field, command or value changes shape**, so
  it is a rendezvous amendment rather than a wire one: a bridge built against
  v1 before this is a bridge built against v1 after it, provided it was already
  reachable — which every existing bridge is, since Windows resolves exactly as
  it always did.
- **2026-08-19** — `HelloResult.guidance` added (§3, spec 0022 A.5). Additive and
  optional, so it needed no version bump under either forward-compatibility rule
  above: a newer bridge sending it to an older server has the field ignored, and
  a newer server receiving nothing from an older bridge falls back to
  `getGuidance`. Both directions degrade, which is what the rule is for.
