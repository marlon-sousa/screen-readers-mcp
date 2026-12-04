# screen-readers-mcp

An MCP server that gives an AI agent a **real screen reader**. The agent presses
keys, hears what the reader speaks, reads what it sends to a braille display,
and — when it gets stuck — asks the human sitting at the machine.

The first supported reader is **NVDA** on Windows. Others can join: the server
itself knows nothing about NVDA, and each reader ships its own bridge.

## Why you would want this

Testing whether something is usable with a screen reader has always meant a
person doing it: install the build, press the keys, listen to what is said,
decide whether that is right. That loop cannot be automated by inspecting the
accessibility tree, because the tree is not what a user experiences. A control
can be perfectly exposed to the platform API and still be announced as nothing
at all.

This project hands the same loop to an agent, unchanged in kind: it presses the
keys and it listens. So an agent can

- **test an NVDA add-on** the way its users will meet it — the original reason
  this exists;
- **check an application** for how it actually sounds while you tab through it;
- **reproduce a bug report** that only shows up under a screen reader;
- **help a blind developer** drive a reader and report back what it heard.

The agent works on your machine, with your reader, in your session. Nothing is
simulated.

**This gives an AI agent full control of your computer.** Through the bridge,
the agent can press any key and type anything, as you: open programs, read,
change or delete your files, send messages, install software. It does whatever
it is instructed to do — by you, or by anything it reads that manages to
instruct it, such as a web page, a document or an email. Use it only with an
agent and instructions you trust, watch what it does, and stop the bridge when
you are not using it.

## How the pieces fit

Three links, each talking only to the next:

```mermaid
flowchart LR
    accTitle: The chain from an AI agent to NVDA
    accDescr: An MCP client speaks MCP over stdio to the screenreader-mcp server. The server speaks JSON lines to the NVDA MCP Bridge add-on, over a local named pipe on the same computer or over TLS from another one. The add-on drives NVDA.
    A["Your MCP client<br/>(Claude Code, …)"] -->|MCP over stdio| B["screenreader-mcp<br/>the server"]
    B -->|JSON lines over a local<br/>pipe, or TLS from<br/>another computer| C["NVDA MCP Bridge<br/>the add-on"]
    C --> D["NVDA"]
```

1. **Your MCP client** — Claude Code, or any MCP client — launches the server
   and calls its tools.
2. **`screenreader-mcp`**, a single executable, translates those tool
   calls into commands for one connected reader. It never connects on its own:
   the agent asks it to.
3. **NVDA MCP Bridge**, an NVDA add-on, does the work inside NVDA — captures
   speech and braille, presses gestures, answers questions about focus.

The two halves are separate programs on purpose. Restarting NVDA is itself
something a test may want to do, and the server has to survive it.

By default everything stays on your computer: the bridge listens on a Windows
named pipe that only your own account can open. To let an agent on another
computer drive your NVDA, you switch the bridge to TLS in its dialog and choose a
password; the agent's side then needs the address, the port and the bridge's key
fingerprint. Whoever has that password can press any key on your computer as
you, which is full control of it, so the bridge warns you before it first
listens on the network and starts only if you continue. The add-on's README covers your side, and the server's README,
under "A reader on another machine", covers theirs.

## Getting started

You need NVDA 2026.1 or later. Both halves are on the project's
[Releases page](https://github.com/marlon-sousa/screen-readers-mcp/releases), and each has its own version number. They do not need to
match: what has to match is the **wire protocol version**, which every release
names in its notes. A server and an add-on that speak the same protocol version
work together.

### 1. Download the server

From the newest `screenreader-mcp` release, download
`screenreader-mcp-<version>-windows-amd64.exe` and keep it anywhere you like. It
is one file with no runtime to install.

On macOS or Linux, for an agent there that drives NVDA on another computer over
TLS, build the server from source as [CONTRIBUTING.md](CONTRIBUTING.md#building-from-source)
describes.

### 2. Install the add-on

From the newest NVDA MCP Bridge release, download
`nvdaMcpBridge-<version>.nvda-addon`, open it with NVDA, and restart NVDA when
prompted.

### 3. Start the bridge

Nothing listens until you say so. Open **NVDA menu (NVDA+n) → Tools → NVDA MCP
Bridge…**, and press **Start**. Tick **Start bridge automatically when NVDA
loads** if you would rather not do this again after every restart.

The same dialog chooses the connection mode — named pipe (the default), or TLS
for an agent on another computer — sets what happens when an agent keeps you
silent for too long, and shows what the bridge is doing right now.

### 4. Register the server with your MCP client

For Claude Code:

```sh
# Windows
claude mcp add --scope user screenreader -- C:\path\to\screenreader-mcp-<version>-windows-amd64.exe
# macOS / Linux, built from source
claude mcp add --scope user screenreader -- /path/to/screenreader-mcp
```

No arguments are needed: the binary ships knowing where our bridges listen.

Then ask your agent to list the readers it can reach, and to connect to one.

## A session, end to end

Ask an agent to check something, and this is the shape of what it does:

1. **`list_readers`** — which readers do I know, and is one listening?
2. **`connect_reader`** with `reader: "nvda"`, a **capture mode** and a
   **persona**. The session opens with a one-sentence summary — the reader and
   its version, the operating system, the reader's language, the keyboard layout,
   and what this reader does not offer — then the features it lists, the stance
   that persona puts the agent under, and what this machine does about long
   silences.
3. Read **`screenreader://reader-guidance`** — the connected reader's own list
   of the commands that stance may use, resolved out of the running reader
   rather than transcribed, so it is right even where you rebound something.
4. **`press_gesture`** `["sr+control+f"]` — press the keys a user would press,
   **and read back what the reader said in the same answer**.
5. Decide whether that is right, and press the next thing.
6. **`disconnect_reader`** at the end; NVDA gets its speech back.

**Step 4 is one call, not three.** After each key the reader waits a short grace
window (`grace_ms`, 100 by default) and returns the speech that arrived, so
`press_gesture` and `type_text` hand you their own bookmarks and the window
between them. You do not follow them with `wait_for_speech_to_finish` and
`get_speech`.

What that grace window cannot do is wait out something slow. **An empty `speech`
means nothing had arrived by that instant — not that nothing happened.** A
window opening or a page loading legitimately takes longer: read again from
`speech_to`, or `wait_for_speech` for a phrase you expect. Never re-press a key
because the first result looked quiet; that presses it twice.

**Getting the application you are testing in front is not one of these steps**,
and there is no tool for it. Focusing a window is the desktop's job, not the
screen reader's — so the agent switches to it the way a user would, then listens
for the window title to confirm it arrived.

One wrinkle shapes how that is done: a gesture is a **discrete press and
release**, so a modifier cannot be held down across several keys. Holding alt and
tabbing repeatedly to reach the fourth window back is not expressible — sent
twice, `alt+tab` returns you where you started.

**On Windows**, the two routes that survive that are naming the application
(Start menu, `type_text` its name, Enter) and a switcher that stays up once the
keys are released — `control+alt+tab` for the window switcher, or `windows+tab`
for task view. The `screenreader://guidance` resource states the *property* to
look for rather than these keys, because it is static and reader-agnostic: it
cannot know which reader is connected, and the reader is what fixes the platform.

Launching the application in the first place is setup: do that with whatever
tooling you already use, outside this server.

The server tells the agent all of this itself — see
[What the agent can read](#what-the-agent-can-read) below.

## Who the agent connects as

`connect_reader` will not open a session until the agent says **who it is
standing in for**. That is not bookkeeping: it decides what a finding from the
session means, and it is fixed for the session, because a stance cannot be
retrofitted onto a run that already happened.

| Persona | What it stands in for |
|---|---|
| `user` | An ordinary, non-expert screen reader user. The vocabulary is bounded to what the platform's accessibility contract assumes of such a user, plus the reader's ordinary reading commands. If a task needs anything that reaches past focus — object navigation, a review cursor, a simulated click — **the task has failed** rather than being worked around. |
| `validator` | The same driving vocabulary and the same limits, so that "reachable" means the same thing in the agent's report as in a user's, plus introspection to characterise what it finds. It may step outside the vocabulary only to describe a failure it has **already** found, never to get past one, and it says so when it does. |
| `expert` | Nothing is off limits — the reader's own log, configuration and internals are the instruments it came for — because it is working out how the thing behaves rather than returning a verdict. |

The server states the **rule**; the connected reader states the **instances**:
which of its own commands fall inside an ordinary user's vocabulary. The reader
reads them out of itself while it runs, so a rebound key is described as it
actually is on that machine, not as the manual says it should be. How NVDA does
this is in [the add-on's README](bridges/nvda/README.md).

## The tools

Twenty-seven tools, and **every one of them is advertised from the moment the
server starts**. Four work with no session at all; the rest are *gated* — they
exist, they are listed, and they refuse with a precondition until a reader is
connected **and** has listed the **feature** that tool needs — a dotted name
such as `query.braille` or `input.keys`. NVDA lists all sixteen features;
VoiceOver lists seven, and has no braille, mode state, configuration, log, page
snapshot or person-speaks-first. Connecting does not add tools and
disconnecting does not withdraw them; what changes is what they can do.

When a tool fails, its answer is two text blocks: a sentence to read, then JSON
to branch on — `{"error": "featureNotOffered", "feature": "query.braille"}`,
`{"error": "notConnected"}`, `{"error": "invalidGesture", "gesture": …,
"reason": …}` and so on — so an agent never has to match the wording.

### Finding and connecting

| Tool | What it does |
|---|---|
| `list_readers` | The readers this server can reach, their endpoints in the order they will be tried, and whether something is listening. Liveness is `listening` or `not listening` for a local endpoint, and `unknown` for TLS, which cannot be tested without connecting. |
| `connect_reader` | Opens the session. Takes the reader name, a **capture mode** and a **persona** — all three required — and optionally `normalize` and a reader log level. |
| `disconnect_reader` | Ends the session. The reader restores everything it changed. |
| `status` | The connection right now — and with a session live it makes a real round trip, so the answer is proof rather than a cached guess. |

**Capture mode** is chosen at connect time and fixed for the session:

- **`silent`** — the reader's speech is captured and suppressed. The human hears
  nothing, capture is deterministic, and nothing waits on audio. This is what an
  automated run wants, and it is the right choice for almost every session.
- **`live`** — the reader speaks normally and is captured by observation. Choose it
  when a human needs to hear the run as it happens, or when how something
  *sounds* is itself what you are testing.

A live session is paced by **audio**: anything the reader reads aloud takes as
long to produce as it takes to say, where a silent one has no sound to wait for
and can answer far faster. So a timeout tuned in one mode may be badly wrong in
the other.

Silent mode captures speech **in full**: the bridge copies every utterance
before suppressing it, so nothing an agent reads back is lost, and each
utterance still carries the log position it was captured at.

On NVDA it costs one kind of entry in NVDA's own log, at its most verbose
levels; [the add-on's README](bridges/nvda/README.md) says which.

**`normalize`** is the other connect-time choice, and most agents should leave
it alone. Some of what a reader tells you is a **sound** rather than words — the
tone NVDA plays when you land in focus mode is the standing example, and it is
information a silent session cannot capture at all. `normalize` asks the reader
to move those signals into speech where it offers the same information both
ways. The default differs by capture mode and is the right one in each: a silent
session normalises, because the human hears nothing anyway and so loses nothing;
a live session does not, because the person at the reader would hear words in
place of the sound they chose, and that is theirs to decide. Whatever was
actually changed comes back in the result, and every key is restored when the
session ends.

### Acting

| Tool | What it does |
|---|---|
| `press_gesture` | Presses one or more gestures, in order, **and returns what the reader said**. Each entry carries its own `speech_from`/`speech_to`, so in a batch you can see which key spoke and which said nothing. `state` reports the modes you cannot hear, sampled when the last window closed. |
| `type_text` | Types literal text into whatever holds focus — layout-independent Unicode, so accented characters and punctuation land correctly — and returns the speech the same way. It does not interpret Enter or newlines and submits nothing; compose that with `press_gesture`. |
| `run_sequence` | Several intentions in **one** call: up to 32 steps and about 30 seconds, dispatched back to back, answered with one merged speech window and a bookmark per step. |
| `set_state` | Puts the reader **into** a mode, rather than toggling it and hoping. |

Keys are written the way the **platform's** own documentation writes them —
`windows+d` and `control+home` on Windows, `command+q` on a Mac — and the screen
reader's own key is `sr` on every reader (`nvda` is also accepted on NVDA, `vo`
on VoiceOver). `+` presses keys together, and the list is a sequence, so a
layered command is two entries: `["sr+control+shift+a", "m"]`. The bridge
checks the whole list before pressing anything and refuses, by name, a key its
platform does not have, pressing nothing. `screenreader://key-notation` lists
every name; which combinations do what on this reader is
`screenreader://reader-guidance`, which reads them out of the running reader.

**`run_sequence` has six kinds of step**: `press_gesture`, `type_text`, `delay`
(a fixed wait, for the *application's* known timing), `settle` (wait for the
*reader* to stop talking, for its unknown latency), `wait_for_speech` (block
until an utterance contains your text, then carry straight on) and `read`
(orient afterwards). Steps reach the reader a fraction of a millisecond apart,
so timing that is impossible across separate calls — interrupting a command that
finishes in a second and a half — is expressible here. The whole plan is checked
against the features this reader listed **before the first keystroke**, so a plan
naming something it cannot do is refused entire, naming the step. A plan aborts
on the first failure and nothing is undone: keystrokes cannot be un-pressed. And
a plan is a bet placed in advance — its steps cannot react to what they hear,
only stop — so if what you do second depends on what you heard first, that is
two calls and should be.

**`set_state` exists because a toggle is not a way to arrive anywhere.** Browse
mode and focus mode are reached with the same key, so pressing it is a coin flip
whenever the page may have changed the mode itself — and a wrong guess sends
every keystroke after it somewhere else. `set_state` says where you want to be:
already there does nothing at all, no sound and no announcement, and the result
says both the state afterwards and whether this call moved anything. Press the
gesture instead when the toggle itself is what you are testing.

### Listening

`press_gesture` and `type_text` already return the speech their own action
caused, so these are for what they do not cover: watching something you did not
trigger, reading on after a slow effect, and asserting.

| Tool | What it does |
|---|---|
| `get_speech` | Everything spoken since an index, one entry per utterance — each with its text, its index, and the `logPosition` it was captured at — plus the half-open range `[fromIndex, toIndex)` it covers, so `toIndex` is exactly the `since_index` to pass next. |
| `get_last_speech` | Just the most recent utterance, and the index it occupies. |
| `get_next_speech_index` | A bookmark for "now". You do **not** need this when you are the one acting — `press_gesture` and `type_text` take their own. It is for marking a moment when something *else* is about to speak. |
| `wait_for_speech` | Blocks until an utterance containing a given text is spoken. `after_index` is an **inclusive** left edge, like every other index here, so a bookmark taken before acting matches the very first utterance the action caused. Not finding it is a normal answer, not an error — which is how you assert something was **not** announced. |
| `wait_for_speech_to_finish` | Waits until the reader has stopped speaking. **Not** the step after every action; it is for a long deliberate announcement, or the reader reading a whole document aloud. It can never prove the reader is finished, only that it stopped answering. |
| `get_braille` | What the reader sent to the braille display, on its own indices. What is brailled is often abbreviated differently from what is spoken, which is exactly why it is worth checking both. |

### Reading the whole document

| Tool | What it does |
|---|---|
| `get_document_snapshot` | The whole document the reader is showing, as the flat lines a user arrows through — headings with their level, links, radio buttons with their state, in the reader's own words. One call instead of one round trip per line. |

This is not a structural read of an object model. It is the same text the person
at the reader reads, which is what makes it evidence about the reader rather
than about the platform API underneath it.

It is a **still frame**. `capturedAt` says when it was taken; a live region
updating afterwards, content still loading, an infinite scroll — none of that is
in it, and nothing in the answer can tell you it happened. To see change, take
another snapshot and compare. Call it with no parameters for the whole document,
which is the ordinary use; `fromLine`, `maxLines` and `maxChars` exist for the
page you already know is enormous, and two bounded calls are **two moments**, so
only the unbounded call returns a coherent picture.

`hasDocument: false` means the focus is not in a document at all — a dialog, a
native application, the desktop. That is an answer, not a failure; there the only
way to read is still the reader's own navigation commands.

### Asking the reader about itself

| Tool | What it does |
|---|---|
| `get_focus_info` | The focused object: name, role, states, value, owning application. |
| `get_state` | Mode state — browse/focus mode, speech mode, sleep mode, input help. |
| `get_config` | Reads one setting from the reader's own configuration, by key path. |
| `set_config` | Writes one. This changes a live setting on a real person's screen reader: read it first, and put it back. |

Roles, states and key paths are the reader's own vocabulary — on NVDA, a key
path looks like `["speech", "symbolLevel"]`.

These are for **asserting** and for **surveying**, not for finding out where you
are. A user finds that out by pressing the reader's report-focus command and
listening; an agent that orients by reading the object model is testing the
platform's accessibility API rather than the screen reader. They also earn their
keep when the reader answers with a sound rather than words, where there is no
speech to assert on.

### Following the reader's own log

| Tool | What it does |
|---|---|
| `get_log_position` | Marks the log at this instant and returns the mark, plus the wall-clock time, for lining it up against a session transcript or a human's account of when something happened. Returns no records. |
| `get_log` | A filtered slice of the reader's diagnostic log. Three mutually exclusive ways to say which records you want — from a mark, from N seconds ago, or by the command that was running — and supplying more than one is an error. |
| `wait_for_log` | Blocks until a matching record appears, or the timeout elapses. How you catch an intermittent fault, and how you assert nothing went wrong. |
| `set_log_level` | Raises verbosity for the rest of the session. |

A log level **cannot be raised retroactively**: what was not logged when it ran
was never recorded, and no filter can recover it. Raise the level, re-run the
thing you are debugging, then read.

Speech entries carry the log position they were captured at, so an agent can
jump from "it said the wrong thing" straight to what the reader was doing
internally at that moment.

### Talking to the human at the machine

This matters more than it sounds. In a silent session the person at that
computer **cannot hear their screen reader and cannot read your chat window**.
They are, for the duration, dependent on these tools.

| Tool | What it does |
|---|---|
| `announce` | Speaks a message out loud, audible even in silent mode. It only tells — there is no way to reply. Use it when you genuinely need someone's attention, not to narrate progress. `press_gesture` and `run_sequence` take an `announce` of their own, spoken before anything is pressed and costing no extra round trip. |
| `ask_user` | Asks a question or requests an action, and returns immediately with a ticket. Speech is handed back while the question is open, so the human can actually do what was asked. |
| `wait_for_user_reply` | Polls that ticket until the human answers or the window expires. The answer carries the words they sent, when they sent any. |
| `listen_to_user` | Reads what the human sent **unasked**. On a reader with the `interact.listen` feature the person can stop the agent at any moment and send it a message, and every other tool on the reader is refused until the agent has listened. Waits up to its timeout when nothing has been sent, so a long call left running in the background keeps the agent reachable while it works. |

What comes back confirms a message was **said**, never that it was heard.

How the person hears a question, answers it, writes to the agent first, and
stops everything is the reader's part, described in its own README. On NVDA, one
gesture, **NVDA+control+shift+a**, leads to all of it, including a panic key
that ends the session and gives speech back whatever state the agent, the server
or the connection is in. [the add-on's README](bridges/nvda/README.md) has the details.

## What the agent can read

Besides tools, the server publishes six documents an MCP client can fetch:

| Resource | What it holds |
|---|---|
| `screenreader://guidance` | **How to drive a screen reader** — what a screen reader is, who you can connect *as* and the full profile of each persona, the act-and-listen loop, what a successful result does and does not mean. Static, so an agent can read it *before* connecting, which is when it needs it. Worth reading yourself. |
| `screenreader://reader-guidance` | **The connected reader's own account of the stance you declared** — which of *its* commands make up the ordinary vocabulary, which of them reach past focus and are therefore out of bounds, and what that reader cannot do for you at all. Readable only once a session exists, because the reader is what fixes the platform. |
| `screenreader://tools` | **Every tool this build has**, with the feature that gates it and the shape of what it takes and returns. Served live and never cached, so it describes the server that is actually running — which is what makes it the answer when a client is holding a tool list from an older build. |
| `screenreader://key-notation` | **How to write a key for `press_gesture`** — every key name the platform accepts, its other spellings, and the names it refuses with a correction. For the connected reader's platform, or for every platform when nothing is connected. |
| `screenreader://info` | Which reader is connected, its version, the machine it runs on — operating system, the reader's language, the keyboard layout — the capture mode, the persona, the features it listed and what each means — **and whether a human is expected at that machine**. Re-readable at any time: an agent that has lost its context recovers these facts here instead of throwing the session away to ask for them again. |
| `screenreader://session-record` | What this session has done so far, from the server's own traffic. |

The split between the first two is deliberate: the
server states the **rule** — *a command that re-reads what is already there is
available to everyone; a command that reaches what focus cannot is not* — and the
bridge states the **instances**, because they are keystrokes on NVDA and touch
gestures on a phone, and the server does not learn which reader it is driving
until the handshake answers.

## Safety

The failure that matters here is a screen reader that has gone silent on a blind
user. A bridge is held to four rules that prevent it:

- **Nothing listens until the person at the machine starts it**, and a
  listening bridge changes nothing until a session connects, so it is safe to
  leave installed.
- **Speech comes back on every way a session can end**: the agent
  disconnecting, an error, a timeout, a lost connection, the reader shutting
  down, and the person's own panic key.
- **A silence has a ceiling, set at the reader's machine.** The person is warned
  when nothing has been said to them for a while, and gets their speech back if
  it goes on. No tool in this server can change that limit: an agent that could
  raise its own ceiling does not have one. Capture is unaffected when it lifts.
- **The agent is told whether anybody is there.** `connect_reader` and
  `screenreader://info` both carry it, so a well-behaved agent narrates before a
  long stretch of work on an attended machine — which resets the clock, so a
  narrating agent never meets the ceiling at all — and does not spend round
  trips talking to an empty room on an unattended one.

One session at a time, in either transport. While a session runs, the bridge
hangs up on any other connection at once, and that caller is told the bridge is
most likely in use.

How NVDA keeps each of these — it never swaps your synthesizer, and the
ceiling's defaults are 45 seconds to the warning and 90 to the restore — is in
[the add-on's README](bridges/nvda/README.md).

**A bridge on the network hands over the computer.** In TLS mode, whoever has
the password can press any key and type anything as the person logged in, and
hear what the reader says. The bridge says this before it first listens and
starts only on Continue, announces every connection and every failed attempt,
blocks an address after five wrong passwords, and announces each time it starts
on the network by itself. None of that makes a weak or shared password safe:
give it only to people you trust, prefer a private network such as Tailscale or
WireGuard to an open port, and stop the bridge when you are not testing.

This is a development tool. It injects keystrokes and reads back what the reader
says, and it is not designed for — and should not be relied on in — secure
screens.

## More reading

- [server/README.md](server/README.md) — the server: configuration, endpoints,
  and what to do when something does not work.
- [bridges/nvda/README.md](bridges/nvda/README.md) — the NVDA add-on, feature by
  feature.
- [CONTRIBUTING.md](CONTRIBUTING.md) — building from source and contributing.

## License and warranty

GPL version 2 or later. See [LICENSE](LICENSE) and COPYING.txt.

This software comes with **no warranty of any kind**, to the extent the law
allows; sections 11 and 12 of COPYING.txt say so in full. You use it at your own
risk, including the risk of letting another computer drive yours described under
[Safety](#safety).

To report a security problem privately, see [SECURITY.md](SECURITY.md).
