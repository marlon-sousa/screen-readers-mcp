# 0063 — The person at the reader accepts each session

Status: **agreed in conversation 2026-12-05**. Board entry **11.45**,
outside the lanes: it changes the wire contract, the server and the NVDA
bridge. It ships with **11.46**, the amendment to
[spec 0062](0062-releases-a-site-can-list-and-a-program-can-check.md) that makes
the bridge's dialog check for updates when it opens, as **0.1.0-alpha.3** of
both components.

The one-line summary:

> **Unless the person has said otherwise, the NVDA bridge asks before every
> session: when an agent's `hello` arrives, a dialog says who is asking and in
> which mode, and nothing happens to NVDA until the person allows it; the
> bridge tells the server it is waiting, so the server waits as long as the
> person may take.**

## Why

Today anything that can open the bridge's endpoint controls NVDA, and the
person learns about it afterwards, from "MCP session open, as user". On the
local endpoint that is anything running under their Windows account; over TLS
it is anyone holding the password. Both are real boundaries, but neither is the
person agreeing to *this* session — and a silent session takes their speech
away the moment it starts. A prompt turns every session into one the person at
the machine allowed, and it costs one keystroke.

## Part 1 — decisions, agreed in conversation on 2026-12-05

1. **A setting, "Accept connections without asking", off by default.** Off,
   the bridge asks before every session. On, it behaves as it does today: the
   session starts, and NVDA says "MCP session open, as …". Its `config.ini`
   key is `autoAccept`. People updating from alpha.2 get the prompt, and the
   changelog says so.
2. **"This machine is unattended" forces it on, without overwriting it.** An
   unattended machine has nobody to answer, so it never asks. The two settings
   are stored separately and the bridge asks only when **both** are off. While
   unattended is ticked, the auto-accept checkbox shows as checked and is
   disabled; unticking unattended shows the person's own choice again, which is
   unchecked unless they ticked it themselves. The unattended checkbox's label
   says it also accepts connections, because a disabled checkbox leaves the tab
   order and the person must not have to wonder where the setting went.
3. **When the bridge asks: after the password, after `hello`, before `hello`
   acts.** Over TLS the order is the key check, the password, `hello`, the
   prompt, the reply. A connection that has not proved the password never
   reaches the person: otherwise anyone who can reach the port could put
   prompts on their screen, or wear them down until they accept without
   reading. On the local endpoint, which has no password, it is `hello`, the
   prompt, the reply. The prompt comes before `hello` builds anything — no
   capture, no silence, no log level, no normalisation — so a silent session
   cannot mute the prompt that asks about it, and a refused one leaves NVDA
   exactly as it was.
4. **What the prompt says.** A dialog of its own, brought to the front, titled
   "NVDA MCP Bridge: allow this session?". Its text names where the agent is
   ("this computer", or the address it connected from), the mode, and the
   persona when one was given — for example: *"An agent on 192.168.1.20 wants
   to control NVDA in silent mode, as a user. While the session lasts you will
   not hear NVDA; NVDA+control+shift+a then P ends it at any time."* Live mode
   says instead that NVDA keeps speaking while the agent works. Two buttons,
   **Allow** and **Refuse**. The question is in a read-only, multi-line field
   labelled "Request:", and **focus starts there, on no button**: Enter and
   Space do nothing in it, so reaching a button takes Tab or its accelerator
   (Alt+A, Alt+R). Refuse is the default button, Enter presses whichever
   button has focus, and Escape refuses. Whenever the dialog is brought back to
   the front — Alt+Tab from another window — focus returns to that field, so
   switching back can never land a stray key on a button. A double knock at
   988 Hz plays as the dialog appears, so the person notices it even while working in another
   window.

   *Amended in conversation during the live checklist, 2026-12-05.* Focus
   first started on Allow. The first live run was accepted by the Enter that
   sent the maintainer's chat message: it arrived about 20 ms after the dialog
   took the foreground, before NVDA had spoken its title, so a keystroke
   already on its way answered a question nobody had heard. Two remedies were
   tried and dropped in the same conversation — a one-second delay on Allow,
   and focus starting on Refuse — because the maintainer wanted a stray key to
   press no button at all, while Enter keeps pressing a button the person
   chose to focus. The knock was added at the same time.

   Returning focus on activation was not enough on its own. Measured on NVDA
   2026.3.2: after a real Alt+Tab back, Windows does put the keyboard focus
   in the field, but NVDA drops that focus event while it waits for the task
   switcher to leave the foreground, and then announces the dialog itself, so
   the arrows read nothing. A simulated Alt+Tab did not reproduce it. So after
   each activation the dialog waits, for up to two seconds, until NVDA's focus
   has reached it, and if NVDA has settled on the dialog while the field holds
   the focus, it hands NVDA the real focus.
5. **The person has 60 seconds.** Unanswered, the prompt closes and NVDA says
   that the session was refused because nobody answered.
6. **Accepting is the announcement.** A session the person allowed starts with
   the two rising tones alone: they have just said yes, and "MCP session open"
   would tell them what they already know. An auto-accepted session is
   announced as today.
7. **Refusing is a named error.** The reply to `hello` is an error with the new
   code `declined` and a detail `by`: `person` when they refused, `timeout`
   when nobody answered. The session ends, and nothing was changed, so there is
   nothing to restore. The server's `connect_reader` fails with that code and a
   sentence an agent cannot mistake for an unreachable reader: the person at
   the reader declined the session, or did not answer, and the agent should
   ask the human before trying again.
8. **The bridge tells the server it is waiting.** Just before the prompt
   appears, the bridge sends an interim frame for the `hello` request —
   `{"id": <hello id>, "pending": {"reason": "awaitingPerson", "seconds": 60}}`
   — and the final reply follows on the same id. On receiving it, the server
   extends its deadline for that request to the stated seconds plus its usual
   five seconds of slack, so the bridge's own timeout always fires first and
   the server hears `declined` rather than giving up. A bridge that hangs
   before sending anything still fails after the usual 15 seconds. The frame is
   general — any request may be answered by one or more `pending` frames
   before its reply — but only `hello` sends one today.
9. **While the prompt is open the bridge keeps listening.** If the agent's
   connection closes, the prompt closes and NVDA says the request was
   withdrawn, so the person can never allow a session that no longer exists.
   The panic gesture and Stop close it too, as a refusal.
10. **No compatibility with alpha.2.** The maintainer approved in conversation
    on 2026-12-05 changing the frozen contract in place, which
    [`shared/AGENTS.md`](../shared/AGENTS.md) allows until 0.1.0 is tagged: a
    `pending` frame is something an alpha.2 server cannot read, and it is sent
    to every server that connects. An alpha.2 server against an alpha.3 bridge
    that asks fails to connect; release both together. `PROTOCOL_VERSION`
    stays 1, because the update check offers only releases of the same
    protocol and a bump would hide alpha.3 from everyone running alpha.2. This
    PR edits `specs/wire/v1/baseline.json` by hand under that approval.
11. **Pairing asks too.** `screenreader-mcp pair` sends a real `hello` to learn
    the reader's name, so the person sees the prompt. The bridge cannot verify a
    client's claim that it is only pairing, and whoever pairs reads the
    fingerprint from the bridge's own dialog, so someone is there to allow it.
12. **Tests and harnesses do not ask.** `wiring.build_session` takes the prompt
    as an optional collaborator; without one the bridge never asks. The
    conformance bridge passes none, so conformance is unchanged. A live run of
    `scripts/live_test.py` meets the real setting, and
    [`CONTRIBUTING.md`](../CONTRIBUTING.md) says to tick "Accept connections
    without asking" for it.
13. **The VoiceOver bridge does not ask.** It gains the contract's new shapes
    in its Swift binding, because `scripts/drift.py --swift` requires it, and
    nothing else.

## Part 2 — the wire

| Shape | Change |
|---|---|
| `Response` | gains `pending: Pending \| None`. A response with `pending` set carries neither `result` nor `error` and is not final: the final response for the same id follows. |
| `Pending` | new: `reason: str` (an open set; `awaitingPerson` is the one value) and `seconds: float`, how long the bridge will wait at most before it answers. |
| `ErrorCode` | gains `declined` (open enum, `x-open`). Its `data` carries `by`: `person` or `timeout`. |

[`specs/wire/v1/protocol.md`](wire/v1/protocol.md) documents both under the
envelope and the handshake, and states the ordering of decision 3.

## Part 3 — class/file layout

**Shared** (`shared/`)

| File | Role | Collaborators |
|---|---|---|
| `screenreader_wire/protocol.py` | gains `Pending`, `Response.pending`, `ErrorCode.DECLINED` | copied into the add-on by `sync_shared.py`; tested by `tests/unit/test_protocol.py` |
| `specs/wire/v1/schema.json` | regenerated | — |
| `specs/wire/v1/baseline.json` | edited by hand, decision 10 | checked by `poe gate-freeze` |
| `specs/wire/v1/protocol.md` | documents the interim frame, the code and the ordering | — |

**Server** (`server/`)

| File | Role | Collaborators |
|---|---|---|
| `adapters/wire/wire.gen.go` | regenerated | — |
| `adapters/bridge/json_lines_client.go` | `call` reads past `pending` frames for its own id, moving the deadline to the stated seconds plus slack; a `pending` frame for another id is a protocol fault, as a mismatched reply is now | tested in `json_lines_client_test.go` |
| `domain/controllers/tools/connect_reader.go` | a `declined` failure reads as decision 7 says | tested |
| `testsupport/` fake bridge | can answer `hello` with a `pending` frame, then accept or decline after a delay | used by the integration tier |
| `tests/integration/` | a `connect_reader` that waits through a pending frame, and one that is declined | — |
| `version/version.go` | `0.1.0-alpha.3` | — |

**NVDA bridge** (under `bridges/nvda/addon/globalPlugins/nvdaMcpBridge/`)

| File | Role | Collaborators |
|---|---|---|
| `domain/ports/connection_prompt.py` | port: `show(question)`, `answer() -> PromptAnswer \| None` without blocking, `close(why)`; owns the DTOs `ConnectionQuestion` (peer, mode, persona, seconds), `PromptAnswer` (`ALLOW`, `REFUSE`) and `PromptClosed` (`UNANSWERED`, `WITHDRAWN`, `STOPPED`) | implemented by `adapters/nvda_connection_prompt.py` and `tests/fakes/connection_prompt.py` |
| `domain/entities/connection_wait.py` | entity: one wait for the person — its deadline, and the outcome from an answer, the clock and whether the channel closed | used by the Session; tested |
| `domain/controllers/session.py` | before dispatching `hello`, when a prompt was given: reads `HelloParams`, writes the `pending` frame, shows the prompt, and keeps polling the channel and the prompt until an outcome; on allow dispatches `hello` and signals the start with tones alone; otherwise replies `declined`, or ends on a closed channel | tested in `test_session.py` |
| `domain/controllers/teardown_reason.py` | gains `DECLINED` | — |
| `domain/ports/bridge_config.py`, `adapters/ini_bridge_config.py`, `tests/fakes/bridge_config.py` | gain `auto_accept`, default `False` | tested in `test_ini_bridge_config.py` |
| `wiring.py` | `build_session` gains the optional `prompt` and passes the transport's `peer` to `SessionConfig` | — |
| `adapters/nvda_connection_prompt.py` | adapter: shows the view on NVDA's main thread, holds its answer, speaks the closing sentence for `UNANSWERED` and `WITHDRAWN` | NVDA edge, in pyright's `ignore` |
| `views/connection_prompt_dialog.py` | the dialog of decision 4 | behind the adapter |
| `views/bridge_dialog.py` | the checkbox, and decision 2's link with unattended | — |
| `plugin.py` | passes the prompt to each new session unless auto-accept or unattended is on, reading both at that moment | — |
| `buildVars.py` | `0.1.0-alpha.3` and its changelog | — |
| `README.tpl.md`, regenerated `README.md` | the setting and the prompt | — |

**Swift** (`bridges/voiceover/Sources/ScreenReaderWire/`): the new `Response`
field, `Pending` and the error code, to satisfy the drift gate.

**Docs:** [`CONTRIBUTING.md`](../CONTRIBUTING.md) for live runs; the site's
Get started and Safety sections mention the prompt.

## Part 4 — what is deliberately not built

- **Remembering an answer.** "Allow this agent from now on" needs an identity
  for the agent that the bridge can verify, and the bridge has none.
- **Asking the VoiceOver bridge's person.** That bridge is not public yet.
- **A different timeout per machine.** Sixty seconds is the one value until
  someone needs another.
- **Compatibility with alpha.2**, decision 10.
