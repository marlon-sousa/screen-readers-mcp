# NVDA MCP Bridge 0.1.0-alpha.3

An NVDA add-on that lets an AI agent **drive NVDA**: press keys, read back what NVDA speaks and brailles, type text, read a whole web page the way you would arrow through it, ask you a question out loud, and follow along with NVDA's log.

The first use case is **functional testing of NVDA add-ons** — replacing the manual "install it, press the keys, listen to what it says" loop — but the same primitives support a wider range of agent-driven NVDA workflows.

* speech capture, in a silent or a live variant
* braille capture
* keyboard gesture injection, in NVDA's own gesture notation
* typing literal text, independent of the keyboard layout
* reading the whole browse-mode document in one go
* announcements through NVDA's own speech, questions you can answer, and messages you can send the agent whenever you choose
* focus and configuration introspection, and putting NVDA into browse or focus mode on purpose
* NVDA's own account of which of its commands an agent of a given kind should use
* a bounded limit on how long an agent may keep you unable to hear
* per-session NVDA log capture at a requested verbosity
* a named pipe for an agent on this computer, or TLS with a password for one on another computer, chosen from a dialog in NVDA's Tools menu
* one command, the agent layer, from which you acknowledge, write to the agent, open the settings, start or stop the bridge, or stop everything and get your speech back

- Minimum NVDA version: 2026.1.0
- Last tested NVDA version: 2026.3.2
- Source and issues: https://github.com/marlon-sousa/screen-readers-mcp

## This add-on is only half of the system

The add-on does not talk to your AI agent directly. It listens on a local endpoint, or on a network address you choose, and speaks a small JSON-lines protocol. The other half — the **screenreader-mcp** server — is a separate program that your agent's MCP client launches. The server connects to this add-on and re-exposes NVDA to the agent as MCP tools.

The chain, top to bottom — each link talks only to the next:

1. Your AI agent speaks MCP over stdio to the server.
2. The `screenreader-mcp` server speaks JSON lines to this add-on, over a local endpoint when both run on one computer, or over TLS when they do not.
3. This add-on drives NVDA itself.

The two halves share one versioned wire contract. What has to match is the **protocol version**, not the version numbers of the two programs: the handshake compares protocol versions and rejects a mismatch with a clear error rather than misbehaving. So any server build that speaks the same protocol version as this add-on will work with it, whatever its own version number happens to be. Each release states the protocol version it speaks.

The split exists for a reason: the server must survive NVDA restarts, since restarting NVDA is itself a thing a test may want to do.

### How it works?

1. Install this add-on.
2. Open **NVDA menu → Tools → NVDA MCP Bridge…** and press **Start**. Nothing listens until you do this — see [Starting and stopping the bridge](#starting-and-stopping-the-bridge).
3. Download the `screenreader-mcp` server from the newest `screenreader-mcp` release on the project's [Releases page](https://github.com/marlon-sousa/screen-readers-mcp/releases): the zip for Windows, which holds the program, `screenreader-mcp.exe`. Extract it into a folder of your choice, and register the program with your MCP client. For Claude Code, this is:

   ```
   claude mcp add --scope user screenreader -- C:\path\to\screenreader-mcp.exe
   ```

   The server takes no arguments: it ships knowing where this add-on listens. Ask the agent to list readers, then to connect to one.

From that point the agent has NVDA available as a set of tools.

## Note about secure mode

This is a development tool: it injects keystrokes and reads back what NVDA says. It is not designed for, and should not be relied on in, secure screens. Where NVDA's GUI is not available, the Tools menu item is simply not added and the dialog cannot be opened.

## Note about safety

**This gives an AI agent full control of your computer.** Through the bridge, the agent can press any key and type anything, as you: open programs, read, change or delete your files, send messages, install software. It does whatever it is instructed to do — by you, or by anything it reads that manages to instruct it, such as a web page, a document or an email. Use it only with an agent and instructions you trust, watch what it does, and stop the bridge when you are not using it.

**You allow each session.** Unless you choose otherwise, the bridge asks you before every session starts, and nothing happens to NVDA until you answer. See [Allowing a session](#allowing-a-session).

Three properties matter more than any feature here, because the failure they prevent is a screen reader that has gone silent on a blind user:

* **The add-on is inert until you start it.** Auto-start is off by default, and even when it is listening it installs nothing with a side effect until a session actually connects. It is safe to leave permanently installed.
* **Your real synthesizer is never swapped.** Silent mode does not replace your synth with a spy driver — the synth you configured stays loaded and valid the whole time (see [Speech capture](#speech-capture)). Ending a session restores speech instantly, with no synth reload that could itself fail.
* **A silence has a ceiling you set.** On a machine you have not marked unattended, the bridge warns you when nothing has been said to you for a while, and gives your speech back if the silence goes on — whatever the agent is doing, and whether or not it is still healthy. See [The silence cap](#the-silence-cap).

On top of that, speech is restored on **every** teardown path — end of session, disconnect, error, timeout, NVDA shutdown, add-on unload — and by the panic key in the agent layer. And because NVDA holds speech filters by weak reference, even an add-on that dies outright lifts its own suppression.

## Features

### Starting and stopping the bridge

The bridge is controlled from **NVDA menu → Tools → NVDA MCP Bridge…**, or from the agent layer: **NVDA+control+shift+a**, then **C** opens the same dialog, and **S** starts or stops the bridge without it. See [The agent layer](#the-agent-layer).

The dialog shows what the bridge is doing right now, and it stays live: if a client connects while the dialog is open, the status updates and is announced without you touching anything.

#### How it works?

The dialog holds these controls, in this order:

* **Connection mode** — a combo box, `Named pipe` or `TLS`. It is enabled only while the bridge is stopped; once it is listening, the mode is locked. To change it: Stop, choose, Start.
* With `TLS` selected, the controls described in [Connection modes](#connection-modes) appear next: Address, Port, Password, the Set password button, Key fingerprint, and Copy fingerprint.
* **Start bridge automatically when NVDA loads** — a checkbox. Off by default. Saved as soon as you toggle it. Each time the bridge starts this way, NVDA says so: "NVDA MCP bridge started automatically, listening on" the pipe, or, in TLS mode, the address and port, followed by a reminder that an agent connected to it can take full control of this computer.
* **Accept connections without asking** — a checkbox, off by default. Ticked, a session starts without asking you first. See [Allowing a session](#allowing-a-session).
* **This machine is unattended (no speech time limit; connections accepted without asking)** — a checkbox, off by default. Ticking it turns off the silence cap, tells a connecting agent that nobody is here to be kept from hearing, and accepts connections without asking, since nobody is here to answer. See [The silence cap](#the-silence-cap).
* **Warn after (seconds)** — how long a silence runs before you are warned. 45 by default.
* **Restore speech after (seconds)** — how long a silence runs before suppression ends by itself. 90 by default.
* **Quick replies…** — a button opening a field with one ready-made reply per line, offered whenever you write to the agent. See [Talking to the agent](#talking-to-the-agent).
* **Check for updates automatically** — a checkbox, on by default. See [Updates](#updates).
* **Updates** — a read-only field saying whether a newer version of this add-on is available, followed by the **Check for updates now** and **Install update** buttons.
* **Start** and **Stop** buttons. Exactly one of the two is enabled at a time, depending on whether the bridge is running.
* A status bar, which NVDA reads with NVDA+End. It shows `Stopped`, `Listening on <endpoint>`, or `Client connected from <who>`, where who is "this machine" or the other computer's address.

The two second counts are disabled while the machine is marked unattended, because there is then no cap for them to configure.

State changes are announced as they happen — "Bridge started", "Bridge stopped", "Client connected", "Client disconnected" — no matter what caused them, and focus moves to whatever control is useful next (to **Stop** once it is listening, back to the mode combo once it is stopped).

**Close** closes the dialog and nothing else. It does not stop the bridge.

### Allowing a session

Before an agent's session starts, the bridge asks you. Two high beeps sound, and a dialog, "NVDA MCP Bridge: allow this session?", says where the agent is — this computer, or the address it connected from — whether the session is silent or live, and whom the agent stands in for. Focus starts in a read-only field holding that question, where Enter and Space do nothing, so a key you were already pressing in another window cannot answer it. Tab to **Allow**, or press Alt+A, to let the session start; Tab to **Refuse**, press Alt+R or press Escape to turn it away. Nothing happens to NVDA until you answer: a silent session does not silence anything before you allow it.

#### How it works?

The agent waits while you decide. If nobody answers within 60 seconds, the dialog closes, NVDA says the session was refused, and the agent is told nobody answered. If the agent gives up first, the dialog closes and NVDA says so, so you can never allow a session that no longer exists.

A session you allowed starts with its two rising tones alone, because you already know it started. A session that starts without asking is announced as before.

In TLS mode the bridge asks only after the agent has given the right password, so nobody without it can put the dialog on your screen.

To stop being asked, tick **Accept connections without asking**. Ticking **This machine is unattended** has the same effect while it is ticked: the box shows as ticked and cannot be changed, and unticking unattended gives you back your own choice.

### Updates

Each time the bridge starts, by hand or by itself, and each time you open its dialog while it is running, it asks the project site whether a newer version of this add-on has been published. A bridge you have not started asks nothing. When it finds one, NVDA tells you once per NVDA run: "NVDA MCP Bridge", the version, "is available".

#### How it works?

Only a version that works with your server is offered: one that speaks the same wire protocol version, and a pre-release only while you are running one.

In the dialog, **Check for updates now** asks at once, and the Updates field says what it found. **Install update** downloads the add-on, refuses it unless its checksum matches the one the project published, and hands it to NVDA, which asks you to confirm the installation and to restart, exactly as when you open an add-on file yourself.

To stop the bridge asking by itself, untick **Check for updates automatically**; **Check for updates now** still works. The list it reads is `https://marlon-sousa.com/screen-readers-mcp/releases.json`.

### Connection modes

Two transports are offered.

* **Named pipe** (the default): `\\.\pipe\nvdaMcpBridge`. Reachable only from this computer, and only by your own Windows account. No password, because Windows already enforces who may open it.
* **TLS**: on an address and port you choose, for an agent on another computer. The connection is encrypted with TLS 1.3, the server recognises this add-on by its key, and the server must prove a password before it can send a single command.

One session at a time, in either mode. While a session is running, the bridge hangs up at once on anyone else who connects, before any password, and NVDA tells you who it refused.

#### How it works?

Choose the mode in the dialog and press Start; the choice is remembered for next time. The status bar shows the endpoint the bridge is actually listening on.

The named pipe needs nothing else. The server on the same computer finds it by itself.

TLS needs three things from you, and none of them has a default, because where your computer listens on a network is your decision:

1. **Address** — the address to listen on. It must be an IP address that belongs to this computer, or `0.0.0.0` for every network interface. A computer name is refused, because a name can point somewhere else tomorrow.
2. **Port** — a number from 1024 to 65535.
3. **A password** — press **Set password…**, type it twice, and press OK. Only a one-way hash of it is stored; the password itself is never written anywhere. You are not asked for the old one when changing it: anyone at this keyboard could delete the stored hash anyway. A new password applies to the next connection; a session already running carries on.

Press **Start** when you are done. The first time, a warning says what TLS grants (see below) and nothing listens until you press **Continue**; **Cancel** is the default button, so an Enter pressed out of habit starts nothing. Tick **Don't show this again** before Continue and the warning is not shown again: the day you accepted it is stored, and the **Network warning** field, the last of the TLS controls, shows it as "accepted on" that date. Until then it says "shown before every start". If anything is still missing or wrong, a message lists all of it, and when you close it, focus is on the control that fixes the first item — the address, the port or the Set password button — so you can correct it and press Start again. Nothing is saved to the configuration until it is valid. If this copy of NVDA cannot check passwords at all, Start and Set password both say "This NVDA cannot verify passwords", and TLS cannot be used.

The first time you choose TLS, the add-on creates its own key and certificate. The **Key fingerprint** field shows the key's fingerprint, which begins `sha256=`; Tab reaches it, and you can read it character by character. **Copy fingerprint**, right after it, puts the fingerprint on the clipboard. If the key could not be read or made, the field says `unavailable` and Copy fingerprint says so.

Whoever runs the server needs three things from you to reach this computer: its address, the port, and the fingerprint. Nothing in them is secret, so you may send them by chat or email; how to enter them is described in the server's own README. If you listen on `0.0.0.0`, give them the address of this computer on the network they will reach it through, since `0.0.0.0` itself cannot be dialled. They also need the password, which they type when the server asks for it.

What to know before turning TLS on:

* **Whoever has the password controls this computer.** A session can press any key and type anything, as you, and hear what NVDA says. Anyone who has the password, or who takes it from the computer the server runs on, can do the same while the bridge listens: open a command prompt, read your files, install a program. Treat it as you would the password to your Windows account, give it only to people you trust, and change it when someone should no longer have it.
* **Starting automatically on TLS asks first, and says so every time.** Ticking **Start bridge automatically when NVDA loads** while TLS is selected shows the same warning, and Continue keeps the box ticked and records that you accepted it. From then on, each time NVDA starts and the bridge starts with it, NVDA says "NVDA MCP bridge started automatically, listening on the network at" the address and port, then "An agent connected to it, from this or another computer, can take full control of this computer; see the documentation to understand the risks". If the warning was never accepted, the bridge stays stopped at NVDA start and says so; start it once by hand to accept it.
* **Windows asks about the firewall once.** The first time NVDA listens on a network address, Windows shows its "allow access" prompt for `nvda.exe`. Answering it needs administrator rights.
* **You are told when another computer connects.** NVDA says "Remote connection from" and the address when a session from another computer starts, and "Remote connection ended" when it ends, even during a silent session.
* **You are told when one fails to.** A wrong password makes NVDA say "Wrong password from" and the address; a connection from a blocked address, "Refused a connection from" the address, "blocked"; and one that breaks off before its password is checked, "Failed connection from" the address. After telling you about one address, NVDA stays quiet about that address's failures for ten seconds, so a scan cannot make your computer chatter; every failure is still written to NVDA's log, with its address and what went wrong.
* **One session at a time.** While a session is running, the bridge hangs up on every other connection the moment it arrives, before any password, and NVDA says "Refused a connection from" the address, "the bridge is in use" — or "from this machine" for a second program on this computer. Whoever was refused is told the bridge is most likely in use.
* **Five wrong passwords block an address until you unblock it.** Five wrong passwords in a row from one address block it; a right password in between starts the count again. NVDA always tells you when it blocks an address — "Blocked connections from" the address, "after 5 wrong passwords" — whatever it has said in the last ten seconds. A block never ends by itself and survives restarting NVDA: the blocked addresses are kept in `nvdaMcpBridge\config\blocked-addresses.json`. A blocked address is refused even with the right password, and whoever runs the server is told a person at this computer must unblock it.
* **Unblock addresses…**, right after Copy fingerprint, opens a list of the blocked addresses with three columns: the address, when it was blocked, and its last attempt, in your local time, newest block first. Select one and press **Unblock** to lift its block; the selection moves to the next row. When nothing is blocked the list is empty and Unblock is unavailable, so Tab goes from the list straight to Close; unblocking the last address puts you back on the empty list. Close or Escape leaves the list. An address blocked while the list is open appears the next time you open it.
* **A dropped network gives you your speech back.** Losing the connection ends the session, and the bridge's own timers restore speech without waiting for a server it can no longer reach.
* **Stop the bridge when you are not testing**, and keep it off the open internet. To reach this computer from far away, a private network such as Tailscale or WireGuard is the recommended route. Forwarding a router port works, but limit it to the addresses you expect at the router or firewall; the add-on itself does not filter by address.
* **The key lives in `nvdaMcpBridge\tls\`** in your NVDA user configuration directory. Deleting that folder makes a new key the next time TLS is used, and every server that knew the old fingerprint will then refuse to connect until it is given the new one. That is the way to reset it; there is no button for it.

### Speech capture

The agent can read back what NVDA said, either as a running indexed stream or as "just the last thing". It can also wait for speech to appear, or wait for NVDA to finish speaking, which is what makes reliable test steps possible.

Capture happens in one of two modes, chosen by the agent when the session opens:

* **Silent** — NVDA's speech is captured and suppressed. Deterministic, and fast, because no audio is produced. This is the mode a test run wants.
* **Live** — NVDA's speech is captured and also spoken normally. This is the mode you want when you are sitting there listening to the agent work.

#### How it works?

In both modes the real synthesizer stays loaded and active. NVDA, and every other add-on, keep seeing the synth you configured, so nothing downstream notices a bridge session is in progress.

Silent mode registers a filter that NVDA applies to every speech sequence before it reaches the synth: the bridge copies the sequence into its buffer and then hands back an empty one, so nothing is synthesized. Stopping the session unregisters the filter and speech resumes immediately. If the bridge's own filter ever raises, NVDA keeps the original sequence — a bug in this add-on fails toward speech, not toward silence.

Live mode hooks the point where speech is queued instead, and leaves the sequence untouched on its way to the synth.

Silent mode loses none of the speech itself: the sequence is copied into the bridge's buffer before the empty one is handed back, so the agent reads exactly what would have been spoken.

One narrow consequence is worth knowing if you go on to read the session's log. NVDA writes the text it is about to speak to its log *after* the point where the bridge substitutes the empty sequence, so those "Speaking …" entries are absent from a silent session. They only appear at the `debug` and `io` log levels in the first place; everything else NVDA logs is identical in both modes.

### The silence cap

A silent session leaves you unable to hear your own screen reader. That is the point of it, and it is also the one thing in this add-on that could strand you — an agent that stops reasoning, a client that hangs, a network hiccup in the middle of a long step. The silence cap bounds it, from this side, without the agent's cooperation.

#### How it works?

While a silent session is running the bridge watches how long it has been since anything was said to you. Nothing the agent captures counts; only what actually reaches your ears does, so an agent that talks to you with **announce** resets the clock simply by doing its job.

Three things can happen, and each is spoken in a way you can tell apart from an ordinary announcement:

* **The warning**, at 45 seconds by default: nothing has been said to you for a while, and the session is still running.
* **Speech restored**, at 90 seconds by default: suppression ends and NVDA talks to you normally again. The session is *not* torn down and capture is not affected — the agent keeps every utterance, every index and every timestamp. What changes is that the words also reach the speakers.
* **Suppressed again**, if a restored session goes quiet: the cap starts over on a fresh bounded window, so it protects you more than once per session.

Both counts are yours, in the dialog, and **no tool in the server can change them.** That is deliberate: an agent that could raise its own ceiling does not have one.

The **unattended** checkbox turns the whole thing off, for the case it does not fit — a test machine in another room with nobody at the keyboard. It defaults to attended, because the costs are not symmetric: a cap on an empty machine wastes nothing but a little speech, and a missing cap on an occupied one is exactly the failure this add-on exists not to cause.

Whatever you choose is told to the agent when it connects, so a well-behaved one adapts: it narrates before long stretches of work when somebody is there, and does not waste round trips talking to an empty room when nobody is.

### Braille capture

The agent can read back the current braille display content, so a test can assert on what a braille user would be reading — not just on what is spoken.

#### How it works?

Nothing to configure. The braille buffer is available for the whole session and is read on demand.

### Gesture injection

The agent can press keys as if you had pressed them: `sr+control+f`, `alt+tab`, `windows+d`, `downArrow`, and so on. Keys are written the way Windows documentation writes them, and `sr` is the NVDA key, which can also be written `NVDA`. A list of keys the bridge cannot press is refused whole, before any of them is pressed.

#### How it works?

Gestures are executed on NVDA's main thread, exactly as a real keypress would be, so the code under test cannot tell the difference. Each key is followed by a short grace window, and whatever NVDA said inside it comes back with the answer — so pressing something and hearing the result is one exchange rather than three.

Gestures land wherever the system focus currently is, and a gesture that has been accepted has not necessarily finished taking effect — NVDA does the work afterwards, on its own thread, and something slow like a page load will outlast the grace window. The agent is told that hearing nothing means "nothing yet", never "nothing happened".

### Typing text

The agent can type literal text into whatever holds focus: a URL, a search phrase, a form field.

#### How it works?

Text is injected as Unicode content rather than as key commands, so it lands correctly whatever keyboard layout is active — including punctuation and accented characters. It does not interpret Enter or newlines and submits nothing; the agent composes that with a gesture afterwards. Like a gesture, it comes back with what NVDA said in response.

### Reading a whole document

The agent can ask for the entire document NVDA is currently showing, as the flat lines you would arrow through — headings with their level, links, radio buttons with their state, in NVDA's own words.

#### How it works?

This is NVDA's own browse-mode rendering, handed over whole. It is not a walk of the accessibility tree: it is the same text you would hear if you read the page from top to bottom, which is what makes it evidence about NVDA rather than about the web engine underneath it.

It is a still frame, taken at one instant. Anything the page does afterwards — a live region updating, content still loading — is not in it. And when the focus is not in a document at all (a dialog, a native application, the desktop) the answer says so, rather than pretending to be empty.

### Announcements

The agent can make NVDA say something of its own — progress reports, "starting step 3", the result of a check.

#### How it works?

The message is preceded by a short cue tone and spoken through NVDA's normal announcement path. In a silent-mode session it is still spoken, which is what you want: the point of an announcement is that a human hears it. It also resets the silence cap's clock, so an agent that keeps you informed never runs into the cap at all.

An announcement only tells you something. There is no way to reply to it — that is what questions are for.

### Questions the agent can ask you

The agent can ask you something, or ask you to do something, and wait for you to confirm.

This matters most in a silent session: while it is running you cannot hear your screen reader and you cannot read the agent's chat window. Questions are how the agent reaches you, and how you answer.

#### How it works?

You hear two low beeps — deliberately lower than the announcement cue, so you can tell a question from a hint before the words begin — then the question and the key that answers it, spoken as one utterance so nothing can be interleaved.

The question ends with how to answer it: press **NVDA+control+shift+a**, then **A** to acknowledge — "I did it", with no words — or **M** to answer in words. **M** opens the message dialog with the question in it and focus on the quick replies, so **Yes** is one Enter away. Speech is handed back to you for as long as the question is open, so you can actually do what was asked. Only one question can be outstanding at a time, and a question that is never answered eventually expires instead of hanging the agent.

### Talking to the agent

You do not have to wait to be asked. **NVDA+control+shift+a**, then **M**, opens a dialog in which you write to the agent at any moment — to stop it, to point something out, to tell it you need a minute — without ending the session and without losing your speech.

#### How it works?

The dialog holds, in this order:

* **Question** — the agent's question, read-only, present only while one is outstanding.
* **Quick replies** — a list; Enter sends the selected reply. The defaults are *Yes*, *No*, *Done*, *Wait, I'm checking something* and *Stop what you're doing*, and the **Quick replies…** button in the bridge dialog edits them. They reach the agent as plain text, with no special meaning.
* **Message** — a single-line field; Enter sends what you typed, and an empty field sends nothing.
* **Cancel**.

From the moment you press **M**, the floor is yours. Every command the agent sends is refused with "the user is typing", so nothing it does can land in your dialog, and anything it is running in sequence stops before its next step. While the dialog is open you hear everything, even in a silent session and even if the agent had turned NVDA's speech off, and nothing you hear while typing is recorded as the application's speech. When you close the dialog, exactly what was changed for it is put back, and a silent session goes quiet again with its usual notice.

Once you send, the agent cannot do anything on your computer until it has read what you sent. If you cancel, it is told you opened the dialog and changed your mind. If focus did not come back to where it was before the dialog, the agent is told that too, because leaving can close a menu or commit an edit.

### Focus, mode and configuration

The agent can ask NVDA directly about the focused object — its name, role, states, value and owning application — about NVDA's own mode state (browse or focus mode, speech mode, sleep mode, input help), and about any value in NVDA's configuration, which it can also change. It can also ask to be put **into** browse or focus mode, rather than pressing the toggle and hoping.

#### How it works?

These read NVDA's own model, in NVDA's own vocabulary: roles and states are the strings NVDA uses, and configuration is addressed by key path, like `["speech", "symbolLevel"]`.

They exist for two jobs: asserting in a test what a control reports about itself, and answering when NVDA signalled something with a beep rather than with words — toggling browse mode, for one — where there is no speech to check. They are deliberately not how an agent works out where it is: a user finds that out by pressing NVDA's report-focus command and listening, and the server tells the agent so.

Setting the mode is there because `NVDA+space` is a toggle, and a toggle is not a way to arrive anywhere. If the page has already changed the mode itself, pressing the key is a coin flip — and a wrong guess sends every keystroke after it into a form field instead of walking the document. Asking for browse mode when you are already in it does nothing at all: no sound, no announcement.

Configuration changes are real changes to your running NVDA. An agent is instructed to read a setting before writing it and to put it back afterwards.

### What NVDA tells the agent about itself

When a session opens, the agent has to declare who it is standing in for — an ordinary **user**, a **validator** checking whether something is usable by ordinary means, or an **expert** taking the mechanism apart. This add-on answers with NVDA's own account of what that means *on NVDA*.

#### How it works?

The server owns the rule — a command that re-reads what is already on screen is available to everyone; a command that reaches what focus cannot is not — and this add-on owns the instances, because they are keystrokes here and would be touch gestures on a phone. So it names NVDA's ordinary reading commands, and it names the escape hatches an agent standing in for a user must not reach for: object navigation, the review cursor, simulated clicks.

**The gesture tables are read out of your running NVDA, not transcribed from the manual.** The add-on asks `inputCore.manager.getAllGestureMappings()` — the same question the Input Gestures dialog asks — so if you have rebound something, the agent is told the binding you actually have. A transcribed table would confidently name a key that does something else entirely on your machine, and a remapped gesture does not fail: it quietly does the wrong thing.

The same document says what is **not** out of bounds and might be assumed to be: browse mode and single-letter navigation are how a user reads a document, not a way around a broken one.

There is one more thing the agent can ask for at connect time. Some of what NVDA tells you is a **sound** rather than words — the tone it plays when you land in focus mode is the standing example — and a session that captures speech cannot hear a tone at all. The agent may ask for those signals to be turned into words for the duration, which the bridge does by setting NVDA's own `passThroughAudioIndication` and restoring it when the session ends. A silent session does this by default, since you hear nothing anyway; a live one does not, because you would then hear words in place of the sound you chose.

### Log capture and session transcripts

Every session records what happened, and the agent can ask NVDA to raise its logging verbosity for the duration of the session — `debug`, `io`, `debugwarning` or `info`. It can also read slices of that log back, mark a position and read forward from it, or block until a matching record appears.

#### How it works?

Both kinds of file land in `nvdaMcpBridge`, inside your NVDA user configuration directory:

* `session-*.log` — the bridge's own transcript of the session.
* `nvda-log-*.log` — NVDA's log, captured for that session.

A requested verbosity raises NVDA's real logging level, not just what is written to the private capture, and it is restored when the session ends. Each family of files is pruned independently, so neither can grow without bound.

At `debug` and `io` levels NVDA is genuinely slower, and the capture fills faster. That is a real cost, not a bookkeeping detail.

### The agent layer

**NVDA+control+shift+a** is the only gesture this add-on binds. It enters the agent layer, NVDA says "Agent mode", and the next key decides what happens:

* **A**: Acknowledges the agent's question at once, with no dialog. With nothing asked, NVDA says "Nothing to acknowledge".
* **M**: Opens the message dialog. With a question outstanding, focus starts on the quick replies; otherwise in the message field. If the dialog is already open, it comes back to the front.
* **C**: Opens the bridge dialog, as from NVDA's Tools menu.
* **S**: Stops a running bridge. A stopped bridge starts with the settings it has, checked exactly as the dialog's Start checks them: NVDA says where it is listening, or names every problem and how to fix it.
* **P**: Panic: stops the bridge, ends any session and restores your speech, then NVDA confirms with "NVDA MCP bridge stopped".
* **H**: Says the keys. The layer stays on, so you can press the key you just heard.
* **Escape**: Leaves the layer silently.

Any other key leaves the layer with a low beep, so a mistyped key is never silent. With no agent connected, **A** and **M** say "No agent is connected"; **C**, **S** and **P** work as ever.

#### How it works?

**S** and **P** both stop a running bridge, and that is deliberate: **S** is the everyday switch and also starts; **P** only ever stops, so reaching for it under pressure can never start a bridge by mistake. Panic does not depend on the agent, the server, or the connection being healthy — that is the entire point of it. The layer has no timeout.

The gesture can be reassigned in NVDA's Input Gestures dialog, under the **NVDA MCP Bridge** category.

## Settings storage

Every preference — connection mode, auto-start, unattended, the two silence-cap second counts, TLS mode's address (`tlsAddress`), port (`tlsPort`) and password hash (`passwordHash`), the day you accepted the network warning (`tlsAcceptedOn`), and the quick replies (`quickReplies`, a JSON list) — lives in `nvdaMcpBridge\config\config.ini` inside your NVDA user configuration directory, under a `[nvdaMcpBridge]` section. The hash is an Argon2id string; the password itself is stored nowhere. TLS mode's key and certificate are the two files in `nvdaMcpBridge\tls\`.

The file writes every key name in lower case, so the date appears as a line beginning `tlsacceptedon`. Deleting that line brings the network warning back at the next start; there is no button for it.

A bridge set to start automatically in TLS mode, with any of the three TLS settings missing or invalid, or with the network warning never accepted, writes the reason to NVDA's log and stays stopped.

They are deliberately **not** NVDA configuration profile settings. Whether the bridge is listening, and whether anyone is sitting at this computer, are properties of the machine you are testing on, not of the application you happen to be focused on.

## What is not here yet

* Listening on IPv6. `0.0.0.0` means every IPv4 interface; an IPv6 address of this computer is accepted, but nothing is promised for it yet.
* A way for the server to ask the bridge to stop listening. Only a person at this computer can stop it.
* Restricting TLS connections by the caller's address. Do that at your router or firewall.

## Contributing and translating

If you want to contribute or translate this add-on, please access the [project repository](https://github.com/marlon-sousa/screen-readers-mcp) and follow the instructions there.

## License and warranty

GNU General Public License version 2 or later. See COPYING.txt.

This add-on comes with **no warranty of any kind**, to the extent the law allows; sections 11 and 12 of COPYING.txt say so in full. You use it at your own risk, and in TLS mode the risk includes another computer controlling this one, as described under [Connection modes](#connection-modes).

To report a security problem privately, use the project repository's **Security** tab, "Report a vulnerability", rather than a public issue.
