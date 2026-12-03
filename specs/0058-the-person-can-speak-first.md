# 0058 — The person can speak first

Status: **agreed in conversation 2026-12-03.** Board entry **11.39**, both lanes, in two PRs:
**11.39a** (lane 1, the NVDA bridge) and **11.39b** (lane 2, the server). Both
ship in 0.1.0, after 11.38a and 11.38b respectively.

The one-line summary:

> **The person at the machine can stop the agent and tell it something, at any
> moment, with one gesture, without ending the session and without losing their
> speech; and the agent cannot carry on until it has listened.**

Everything under "Decided" below was agreed in conversation on 2026-12-03.

---

## Part 1 — why

Today the only way for the person to interrupt an agent is the panic gesture.
It ends the session, restores speech and leaves the agent with a dead
connection; only then can the person say anything, through some other channel.
The one reply channel that exists, `askUser`'s acknowledgement, answers only a
question the agent asked, and carries no words:
`WaitForUserReplyResult.text` is documented as "always empty while the
acknowledgement is a gesture, which carries no text".

So the person can neither start a conversation nor say anything in one.

---

## Part 2 — what the person does — **Decided**

### 2.1 One command, the agent layer — **amended in conversation, 2026-12-03**

**NVDA+Control+Shift+A is the bridge's only gesture.** It enters the **agent
layer**, and NVDA says "Agent mode". The next key decides what happens. Every
key but **H** ends the layer:

| Key | What happens |
|---|---|
| **A** — acknowledge | The agent's outstanding question is answered at once, with no dialog, exactly as the gesture did until now. With nothing asked, NVDA says "Nothing to acknowledge". |
| **M** — message | The message dialog of 2.2 opens. With a question outstanding, focus starts on the quick replies, which answer it; otherwise in the message field. |
| **C** — configure | The bridge dialog opens, as from NVDA's Tools menu. |
| **S** — start or stop | A running bridge stops, and NVDA says "Bridge stopped". A stopped bridge starts with the settings it has, checked exactly as the dialog's Start checks them: NVDA says "Bridge listening on …", or names every problem and adds "Press NVDA control shift A, then C, to fix it". |
| **P** — panic | The bridge stops, as the panic gesture did: any session is torn down, speech is restored, and NVDA confirms. |
| **H** — help | NVDA says the keys: "A acknowledge, M message, C configure, S start or stop, P panic, Escape leave". The layer **stays armed**, so the person can press the key they just heard. |
| **Escape** | The layer ends, silently. |
| Any other key | The layer ends with NVDA's error beep, so a mistyped key is never silent. |

With no session, **A** and **M** say "No agent is connected"; **C**, **S** and
**P** work as ever, because none of them needs an agent.

**S and P both stop a running bridge, and that is deliberate.** S is the
everyday switch and also starts; P is the emergency, which only ever stops, so
a person reaching for it under pressure cannot start a bridge by mistake.

The input help of the gesture is "Agent mode: then A to acknowledge, M to send a
message, C to configure, S to start or stop the bridge, P for panic, H for
help". The spoken hint after `askUser` becomes
"Press NVDA control shift A, then A to acknowledge or M to answer". With the
dialog already open, **M** returns focus to it.

**Why a layer**, amending the agreed draft, which made this gesture always open
the dialog and discontinued the single-press acknowledgement: acknowledging is
the frequent case, and it should not cost a dialog. The maintainer's ruling was
one main command with a key for each act, so **the panic gesture
NVDA+Control+Shift+B is retired** and panic becomes **P** in the layer. Nothing
has been released with the old gesture. Panic costs two keys instead of one,
and the layer has no timeout to race. Entering it is spoken rather than a tone,
so the person always knows which mode the next key goes to.

### 2.2 The dialog

In tab order:

1. **The question** — present only when one is outstanding, twice: as the
   dialog's text, a static text above the field, which NVDA speaks when the
   dialog opens and NVDA+B speaks again; and in a read-only field, so the person
   can review what they are answering by line or by character. **Amended after
   the live run, 2026-12-03:** with only the field, the person had to Shift+Tab
   to hear the question, where NVDA reads a message box's text unasked.
2. **Quick replies** — a list. Enter sends the selected reply. Defaults, in
   order: *Yes*, *No*, *Done*, *Wait, I'm checking something*, *Stop what
   you're doing*. They reach the agent as plain text, with no special meaning.
   *Agree* was the first default until the layer gave acknowledging its own
   key (2.1).
3. **Message** — a single-line edit field. Enter sends what is typed; an empty
   field sends nothing.
4. **Cancel.**

The quick replies are edited from the bridge dialog's new **Quick replies…**
button: a multi-line edit field, one reply per line, stored in `config.ini`.

### 2.3 What the bridge does around the dialog

In this order, on a worker thread of the bridge's own — **amended while coding**:
the first draft said NVDA's main thread, but step 7's focus note has to wait, up
to a second, for NVDA to process the focus event that closing the dialog causes,
and that wait would deadlock the main thread it is waiting for. The dialog itself
is still shown on the main thread, which the worker posts to and then waits on:

1. **Takes the floor**: the conversation state becomes **typing** (Part 3), so
   every command but the exempt ones is refused from this instant. A
   `runSequence` already running stops before its next step.
2. **Notes where focus is**, for the note of step 7.
3. **Makes sure the person can hear**: suspends silent-mode suppression, as
   `askUser` already does; and if NVDA's speech mode is not *talk*, sets it to
   talk, remembering what it was.
4. **Pauses recording**: nothing spoken while the dialog is open enters the
   speech buffer, so the agent never reads the person's half-typed drafts as the
   application's speech.
5. **Opens the dialog**, and waits for Send or Cancel.
6. **Restores exactly what step 3 changed and nothing else**, and resumes
   recording. If the session was suppressing, it suppresses again, marked
   audibly as every re-suppression already is (protocol §6.1 rule 4).
7. **Records the outcome**: on Send, the message joins the queue and the state
   becomes **sent**; on Cancel, a cancellation is queued and the state returns to
   **idle**. Either carries a focus note when focus did not return to where step
   2 found it, naming both.
8. **If a question was outstanding and the person sent something**, the message
   is also that question's answer: `UserPrompt.answer(text)` with the real text.

Focus returning is not the same as nothing having changed: losing focus can
close a menu, dismiss a popup or commit an edit. The note exists so the agent
blames the dialog, not the application, and checks the state again.

---

## Part 3 — what the agent meets — **Decided**

### 3.1 The floor

The bridge holds one **conversation state**:

| State | Meaning | Any non-exempt command returns |
|---|---|---|
| `idle` | Nothing pending. | its normal result |
| `typing` | The dialog is open. | error `userIsTyping`: "The user is typing a message to you. Wait for it with listen_to_user." |
| `sent` | At least one message is unread. | error `listenFirst`: "First, listen to the message the user has sent, with listen_to_user." |

**Exempt**, and always answered:

- `ping` — the server's heartbeat; refusing it would tear the session down.
- `bye` — leaving is always possible.
- `listenToUser` — the way out of `sent`.
- `waitForUserReply` — an agent that asked a question and waits for its answer
  is already listening; when it returns a reply, that message counts as read.

**Reading the queue returns the state to `idle`**, and everything works again.

### 3.2 The wire

`ErrorInfo` gains an optional `code`, a new `ErrorCode` `StrEnum` whose first
members are `userIsTyping` and `listenFirst`. The `message` stays the
human-readable text; the `code` is what a server acts on, so no server ever
parses English. An absent `code` means what every error meant until now.

`PingResult` gains `conversation`: `idle`, `typing` or `sent`, so a server
learns the state from the heartbeat it already sends, and from the faster polls
of 4.2, without a new round trip and without the bridge pushing anything.

New command **`listenToUser`** `{}` → `{ state, messages }`:

- `state` is the conversation state **after** the call.
- `messages` is every unread entry, oldest first, each with:
  - `text` — what was sent; empty for a cancellation;
  - `cancelled` — true when the person opened the dialog and sent nothing;
  - `sentAt` — on the same clock as `emittedAt` (protocol §7.1), so it can be
    placed among the speech entries;
  - `replyTo` — the `askUser` ticket it answered, when it answered one;
  - `focusNote` — present only when focus did not return where it was.
- It **never blocks on the bridge**: while `typing`, it returns
  `{ state: "typing", messages: [] }` at once. Waiting is the server's job (4.2),
  because the bridge serves one request at a time and a held request would block
  everything else.

`WaitForUserReplyResult.text` now carries the real reply, and its docstring
loses "always empty".

A new capability, **`converse`**, covers `listenToUser`. Only the NVDA bridge
announces it, so an agent driving a reader without the dialog never sees a tool
it cannot use. `interact` is unchanged, and the VoiceOver bridge keeps
answering `waitForUserReply` as it does today.

`PROTOCOL_VERSION` does not move: nothing at version 1 has been released
(shared/AGENTS.md).

---

## Part 4 — the server (11.39b) — **Decided**

### 4.1 The tool

**`listen_to_user`** `{ timeout? }`, gated on `converse`:

- If messages are waiting, it returns them at once.
- Otherwise it **waits** — through `typing` and through `idle` — until a message
  arrives or `timeout` passes, and then returns what is there, with the state.
- The timeout defaults to 60 seconds and may be up to 3,600: long enough to be
  the background listen of 4.3.

Every other tool, refused with `userIsTyping` or `listenFirst`, returns that
text to the agent as its error, naming `listen_to_user`.

### 4.2 How the server waits without the bridge pushing

While a `listen_to_user` call waits, the server sends `ping` every **0.5
seconds**, reads `PingResult.conversation`, and calls `listenToUser` the moment
it says `sent`. The 20-second heartbeat is untouched; the fast poll runs only
while a listen call is waiting.

**Measured fact this relies on**: the Go MCP SDK v1.6.1 handles every request but
`initialize` asynchronously (`mcp/server.go`, lines 1441 to 1446, which call
`jsonrpc2.Async` for every call), so a waiting `listen_to_user` does not block
other tool calls at the SDK level. The server's own bridge client must allow a
`ping` to interleave with other commands; 11.39b verifies it and adds an
integration test that runs `listen_to_user` and `press_gesture` concurrently.

### 4.3 The background listen — what agents are told

The agent guidance and the tool description recommend one pattern for an agent
that wants to be reachable while it works on other things:

1. After connecting, start `listen_to_user` with a long timeout.
2. In Claude Code, a call still running after the auto-background threshold
   moves to the background; when the person presses Send, the call returns and
   the agent is notified at once, even in the middle of other work.
3. Handle the message, then start a new background listen.

The threshold defaults to two minutes and is set by
`CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS`; the README recommends a few seconds for
this use. It is the user's setting, documented, never set by us.

Every client gets the floor of Part 3 regardless: an agent that never listens
in the background is still stopped at its next action on the reader.

---

## Part 5 — class/file layout

Bridge paths are relative to `bridges/nvda/addon/globalPlugins/nvdaMcpBridge/`;
server paths to `server/`.

### 5.1 Shared contract

| File | Change |
|---|---|
| `shared/screenreader_wire/protocol.py` | `ErrorCode` and `ErrorInfo.code`; `ConversationState`; `PingResult.conversation`; `ListenToUserParams`, `ListenToUserResult`, `UserMessage`; `Command.LISTEN_TO_USER`; `Capability.CONVERSE`; the `WaitForUserReplyResult.text` docstring. |
| `specs/wire/v1/schema.json` | Regenerated. |
| `specs/wire/v1/protocol.md` | The conversation state, the refusals, `listenToUser`, `converse`; `askUser`'s text loses "there is no reply channel". |
| `bridges/voiceover/Sources/ScreenReaderWire/` | The new shapes and command as Swift value types, no behaviour, so `scripts/drift.py --swift` stays green. |

### 5.2 The NVDA bridge (11.39a)

**Added**

| File | Role | Collaborators |
|---|---|---|
| `domain/entities/conversation.py` | entity: the conversation state and the unread queue. Thread-safe: NVDA's main thread writes, the session thread reads. | Held by `SessionContext`; written by `TalkToAgent`; read by the dispatcher, `PingHandler`, `ListenToUserHandler` and `WaitForUserReplyHandler`. |
| `domain/controllers/talk_to_agent.py` | controller: the sequence of 2.3, from the floor to the recorded outcome, with every restore in a `finally`. | Ports: `MessageDialog`, the session's speech source (suspend, recording), `StateInspector` and `StateSetter` (speech mode), `FocusInspector` (the note), `Clock`; entities: `Conversation`, `UserPrompt`. Built per gesture by `plugin.py` from the current `SessionContext`. |
| `domain/ports/message_dialog.py` | port: `show(question, quick_replies, focus_replies) -> DialogOutcome` (sent text, or cancelled), and `close()`. `DialogOutcome` lives in this file. | Implemented by the adapter below and a fake. |
| `adapters/nvda_message_dialog.py` | adapter: shows `views/message_dialog.py` on the main thread and returns its outcome; `close()` dismisses it from teardown. | Built by `plugin.py`. |
| `views/message_dialog.py` | view: the dialog of 2.2. | Built by the adapter above. |
| `views/quick_replies_dialog.py` | view: edits the quick replies. | Built by `BridgeDialog`; uses `BridgeConfig`. |
| `domain/controllers/commands/listen_to_user.py` | handler for `listenToUser`. | `Conversation`. |
| `domain/entities/agent_layer.py` | entity: which act a key chooses inside the layer of 2.1 — acknowledge, message, configure, start or stop, panic, help (which keeps the layer armed), leave, or leave with an error — as `LayerAct`, an `enum.Enum` in the same file. Pure. | Asked by `plugin.py`. |

**Amended**

| File | Change |
|---|---|
| `domain/controllers/commands/command_handler.py` | Adds the dispatch policy `allowed_while_floor_held`, false by default; true for `ping`, `bye`, `listenToUser` and `waitForUserReply`. |
| `domain/controllers/session.py` | The dispatcher consults `Conversation` before a handler without that policy runs, and answers with the error and code of 3.1. The inactivity watchdog is paused while the state is `typing`. Teardown closes an open dialog through `MessageDialog.close()` and lets `TalkToAgent`'s `finally` restore. |
| `domain/controllers/commands/session_context.py` | Holds the `Conversation`. |
| `domain/controllers/commands/ping.py` | Reports `conversation`. |
| `domain/controllers/commands/wait_for_user_reply.py` | Returns the real text, and marks the matching queued message read. |
| `domain/controllers/session.py`, for `runSequence` | **Amended while coding**: there is no bridge `run_sequence.py`; `runSequence` is the server's, which sends each step as its own command, so the dispatcher's floor check already refuses the step after the person takes the floor. |
| `domain/controllers/commands/registry.py` | Registers `listenToUser`. |
| `domain/ports/speech_source.py` and its adapters and fake | `pause_recording()` and `resume_recording()`, idempotent. |
| `domain/ports/bridge_config.py`, `adapters/ini_bridge_config.py` | `get/set_quick_replies`, defaulting to the list of 2.2. |
| `adapters/nvda_user_prompter.py` | The spoken hint of 2.1; `ACK_GESTURE` becomes `AGENT_LAYER_GESTURE`, same keys. |
| `plugin.py` | `script_acknowledge` and `script_panic` are replaced by `script_agent_layer`, the one bound gesture: it says "Agent mode" and routes each next key through `AgentLayer`, by NVDA's `getScript`, to acknowledge, to `TalkToAgent` for the current session, to the bridge dialog, to starting or stopping the bridge through the same path as the dialog's Start and Stop, or to panic. |
| `views/bridge_dialog.py` | The Quick replies… button. |
| Capabilities announced in `hello` | Add `converse`. |
| `README.tpl.md`, `README.md` | The layer, the dialog and quick replies replace the acknowledgement and panic sections. |
| `README.md` (root) | Its gesture paragraph names the layer, and no longer NVDA+Control+Shift+B. |

**Tests**: mirrored unit tests for every added and amended file, with fakes for
`MessageDialog`; and `tests/integration/test_talk_to_agent_roundtrip.py`, which
drives the real dispatcher: a gesture while a `typeText` is about to run, the
refusals in each state, `listenToUser`, and a question answered through the
dialog.

### 5.3 The server (11.39b)

**Added**

| File | Role | Collaborators |
|---|---|---|
| `domain/controllers/tools/listen_to_user.go` | tool controller: the wait of 4.1 and 4.2. | Ports: `UserListener` through `ToolContext.Listener()` (`listenToUser`), `ConnectionControl.Verify` (the ping), `Clock`; the call's `Done`. |
| `domain/ports/user_listener.go` | port: the `converse` group, `ListenToUser() -> Heard`; `ConversationState`, `UserMessage`, `Heard` and the floor's sentinels `ErrUserIsTyping` and `ErrListenFirst` live in this file. | Implemented by `adapters/bridge/json_lines_client.go` and `fakes/user_listener.go`; handed out by the handshake only on `converse`. |

**Amended**

| File | Change |
|---|---|
| `domain/entities/capability.go` | `CapabilityConverse`. |
| `domain/ports/` (the ping report) | Carries the conversation state. |
| The tool registry and catalog | Register and describe `listen_to_user`. |
| `domain/controllers/tools/wait_for_user_reply.go` | Description: the reply now carries text. |
| The error mapping from bridge to tool result | Passes `userIsTyping` and `listenFirst` through as their text. In practice: `adapters/bridge/json_lines_client.go`'s `BridgeError` carries the code and unwraps it to the port's sentinels, and `domain/controllers/tools/dispatcher.go`'s `FloorError` turns a sentinel into the server's sentence; `run_sequence.go` uses the same sentence for a step refused at the floor. |
| `adapters/bridge/json_lines_client.go`, `adapters/bridge/handshake.go` | `ListenToUser`, the ping's `conversation`, and the `UserListener` handed out on `converse`. |
| `domain/controllers/tools/tool_context.go` | `Listener()`, and `Done`, closed when the client abandons the call. |
| `domain/controllers/tools/dispatcher.go`, `adapters/mcp/tool_binding.go` | `ExecuteUntil` carries the SDK context's `Done` onto the `ToolContext`. |
| `adapters/mcp/sdk_server.go`, `adapters/mcp/tool_binding.go` | The stdio transport is wrapped so that a failed read closes the server's `gone` channel, and each call's `Done` also closes on `gone`; `Run` treats the failed write of an abandoned call's answer after EOF as the same clean exit. |
| `testsupport/mcp.go`, `tests/integration/mcp_listen_to_user_test.go` | The harness exposes the server session and `DropClient`, and a test shows a 3600 s listen ending with its client. |
| `adapters/wire/wire.gen.go` | Regenerated. |
| The guidance documents (`documents/*.md`) | The floor, the refusals, and the background listen of 4.3. |
| `README.md` (server) | `listen_to_user` and the auto-background threshold. |

**Amended while coding.** `listenToUser` is reached through its own capability
port rather than the reader lifecycle, because every gated call in the server
reaches the bridge through a port that is nil when unannounced, and the
lifecycle is ungated. And the tool needed the call's cancellation, which no tool
had before: a read marks messages read, so a listen the client abandoned must
stop before its next read, or the person's message goes to nobody.

**Amended after the first live run.** go-sdk 1.6.1 cancels nothing in flight when
the client's stream ends, and strips cancellation from the context `Run` is given,
so a client that died during a `listen_to_user` left the server running, and the
bridge session open, for the rest of the listen's timeout: measured, a dead
client's 300 s listen held NVDA's session until the server was killed two minutes
later. In a silent session that is the person left mute until the silence cap.
The server now watches its own stream; the same client's session ended within a
second, and the server exits 0.

Adding a tool changes the server's surface, so after redeploying 11.39b an
already-connected MCP client must be reconnected (AGENTS.md, the redeploy rule).

---

## Part 6 — what is deliberately not built

- **True push into the agent's conversation.** Claude Code's channels can do it,
  but they are a research preview limited to allow-listed plugins, and a custom
  server needs a development flag. A later, optional layer that other clients
  ignore.
- **`wait_for_event`.** The background listen is its first instance; the general
  tool is a later entry.
- **The dialog for VoiceOver.** `converse` is absent there until lane 3 builds
  its own.
- **Folding `waitForUserReply` into `listenToUser`.** Once VoiceOver has
  `converse`, the two can merge.
- **A time limit on the dialog.** The floor is the person's for as long as they
  want it; the agent can always `bye`.

## Part 7 — honest limits

- **The floor is not instantaneous.** A `pressGesture` already being executed
  when the person presses the gesture completes; the refusal applies from the
  next command, and `runSequence` from its next step.
- **The focus note says focus left and returned; it cannot say what changed.**
  Whether a menu closed is for the agent to check.
- **The background listen depends on the client.** Clients without
  auto-backgrounding block on a long listen; the guidance tells agents to use a
  short timeout there.

## Part 8 — live checklist (11.39b's PR body)

- [ ] The gesture says "Agent mode"; H then says the keys and the layer stays
      armed, so A pressed next still acknowledges; Escape leaves it silently, and
      an unbound key leaves it with the error beep.
- [ ] With no session, A and M say "No agent is connected", and P stops the
      bridge.
- [ ] After `ask_user`, the gesture then A answers it with no dialog:
      `wait_for_user_reply` returns an acknowledgement.
- [ ] With nothing asked, the gesture then A says "Nothing to acknowledge".
- [ ] During a session, with nothing asked, the gesture then M opens the dialog
      in the message field.
- [ ] After `ask_user`, the gesture then M opens the dialog on the quick
      replies with Yes selected, NVDA speaks the question as the dialog opens,
      the question is readable in its field, and Enter answers it:
      `wait_for_user_reply` returns "Yes".
- [ ] The gesture then P, during a silent session, stops the bridge and
      restores speech.
- [ ] The gesture then C opens the bridge dialog.
- [ ] The gesture then S stops a running bridge, and starts it again; in TLS
      mode with the password removed, S names the problem and says how to open
      the settings, and the bridge stays stopped.
- [ ] NVDA+Control+Shift+B no longer does anything.
- [ ] In a silent session the dialog is heard, and suppression returns
      afterwards with its sound.
- [ ] With NVDA's speech mode set to off with NVDA+S (`set_state` refuses
      `speechMode`), the dialog is heard, and the mode is off again afterwards.
- [ ] While the dialog is open, `type_text` is refused with "the user is typing"
      and nothing reaches the dialog.
- [ ] After Send, `press_gesture` is refused with "first, listen"; after
      `listen_to_user`, it works.
- [ ] The typed message is not in `get_speech`.
- [ ] Cancel lets commands through again, and `listen_to_user` reports the
      cancellation.
- [ ] A background `listen_to_user` returns, and the agent is notified, while it
      is doing something else.
- [ ] Quick replies edited in the bridge dialog appear in the message dialog.

## The inactivity watchdog during a background listen — **agreed in conversation, 2026-12-03**

`ping` deliberately does not reset the inactivity watchdog, so an agent whose
only contact with the reader is a waiting `listen_to_user` would lose its
session after 120 seconds, which would defeat 4.3. So:

- **`listenToUser` resets inactivity**, as an ordinary command does.
- **While a `listen_to_user` call waits, the server calls `listenToUser` every
  30 seconds**, and uses `ping` only for the fast poll of 4.2.

An agent waiting for the person is attending, not abandoned. In a silent session
the silence cap still bounds how long the person cannot hear, so this extends
no silence. When the wait ends, so do the calls, and the watchdog is back to
measuring the agent itself.
