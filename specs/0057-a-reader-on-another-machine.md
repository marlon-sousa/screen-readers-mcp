# 0057 — A reader on another machine

Status: **agreed in conversation 2026-12-03.** Board entry **11.38**, both lanes, in two PRs:
**11.38a** (lane 1, the NVDA bridge) and **11.38b** (lane 2, the server). The
first release, **0.1.0** of the server and of the NVDA bridge, is tagged after
11.38b merges. **Amended in conversation 2026-12-04 by board entry 11.42**: rule
7 of 1.2, the network warning of 3.4, and its rows in 6.2.

The one-line summary:

> **A screen reader may now be driven from another machine, and the price of
> that is paid once, at the door: the connection is TLS, the bridge is known by
> the hash of its public key, and the caller proves a password before a single
> wire message is read.**

Part 1 records the rules for every way this system can be deployed, which were
agreed in conversation on 2026-12-03 and bind every later entry. Parts 2 to 6
are what 11.38 builds: TLS on the hop from the server to a bridge, end to end,
for the NVDA bridge only.

---

## Part 1 — the rules, for every deployment — **agreed in conversation, 2026-12-03**

### 1.1 Two hops, chosen independently

The system has two hops, and a deployment chooses each one separately:

- the **front hop**, from the agent's MCP client to the server;
- the **back hop**, from the server to a bridge.

The back hop is chosen **per bridge, not per server**: one server can hold its
own machine's reader over the local endpoint and another machine's over TLS.

| Flavor | Front hop | Back hop | Built by |
|---|---|---|---|
| Local | stdio | local endpoint | already built |
| Remote bridge | stdio | TLS | **this spec** |
| Remote server | remote (see 1.4) | local endpoint | a later entry |
| Remote hub | remote (see 1.4) | TLS | a later entry |

"Hub" means one server holding **several** machines at once. Until the entry
that builds it, a server holds one reader at a time, as it does today; the
remote bridge flavor is that one reader being on another machine.

```mermaid
---
accTitle: The two hops and how each may be carried
accDescr: The MCP client reaches the server over stdio today, or over a remote front hop that a later entry builds. The server reaches each bridge either over the local endpoint, on the same machine, or over TLS with a password, on another machine. Each bridge then drives its own screen reader.
---
flowchart LR
	client[MCP client] -->|stdio, or a remote front hop later| server[screenreader-mcp]
	server -->|local endpoint, same machine| local[Bridge on this machine]
	server -->|TLS and a password, another machine| remote[Bridge on another machine]
	local --> readerA[Screen reader]
	remote --> readerB[Screen reader]
```

### 1.2 Security

1. **Any hop that leaves the machine is encrypted and authenticated.** There is
   no "trusted network" switch.
2. **A local hop carries no password.** The operating system protects it: the
   named pipe admits only its owner, and the Unix socket relies on its file
   permissions.
3. **TCP always means TLS and a password**, on loopback too. Unprotected TCP is
   no longer a transport.
4. **A bridge is identified by the hash of its public key, pinned by whoever
   dials it.** Not a certificate authority, and not the certificate's own
   fingerprint, so a certificate can be reissued over the same key without
   breaking a pin.
5. **Secrets never pass through the agent.** Passwords live in the environment
   or in a credentials file kept apart from the reader configuration. Tools
   name readers; no tool parameter or result ever carries a password or a key.
6. **The network is off by default, and only a human turns it on.** No tool can
   start a listener, set a password or trust a key.
7. **Exposing a computer to the network is accepted explicitly, by a person who
   was told what it grants** — agreed in conversation, 2026-12-04. Whoever holds
   a bridge's password can press any key on that computer as the user who runs
   the reader, which is full control of it. The bridge asks in its dialog before
   it first listens on TLS (3.4). The server listens on nothing today; when it
   gains a network listener — the remote front hop — turning it on is a setting
   a person writes in its configuration, the code that reads that setting and
   the documentation beside it say what it exposes, and nothing turns it on by
   default.

### 1.3 Connections and the person at the machine

7. **One connection per machine.** A bridge serves one session at a time.
   While it does, it **closes** every other connection the moment it arrives,
   before any handshake or password, rather than leaving the caller waiting, and
   the person at the machine is told someone tried.
8. **One agent session may hold several machines, and several sessions may run
   at once**, as long as no two hold the same machine. (The hub entry builds
   this; 11.38 only has to avoid contradicting it.)
9. **When a session holds more than one machine, every call names its target.**
   A call without one is refused, never guessed. (Also the hub entry's.)
10. **The person at a machine is told when a connection from another machine
    starts and ends**, out loud, because someone elsewhere now controls their
    keyboard.
11. **A broken network never leaves anyone mute.** A dropped connection is a
    teardown, and it is the bridge's own timers that restore speech, never an
    instruction from a server the network can no longer reach.

### 1.4 Contract

12. **The wire contract carries the same JSON lines on every transport.**
    Authentication happens **before `hello`**, in a preamble that only the TLS
    transport has. `PROTOCOL_VERSION` does not move for it (shared/AGENTS.md:
    nothing at version 1 has been released).
13. **The rules describe behaviour, never a language or a library**, so they
    hold whether the server stays in Go or not.
14. **A session lives exactly as long as its connection.** No transport may let
    a session outlive its connection without a bounded timeout and a defined
    teardown. This is why the remote front hop is a later entry with a spec of
    its own: the preferred shape is a relay that carries stdio over TLS, and
    Streamable HTTP is parked until a client that cannot start a local process
    needs it.

---

## Part 2 — the connection, step by step

This is the sequence a TLS connection goes through. Steps 1 to 4 are new; from
step 5 on, everything is exactly what the local endpoint does today.

```mermaid
---
accTitle: How a server connects to a bridge over TLS
accDescr: The server opens TCP to the bridge and completes a TLS 1.3 handshake. It compares the hash of the bridge's public key with the pinned hash and hangs up if they differ. It sends one line carrying the password. The bridge checks whether the address is blocked, then the password against its stored hash, and replies either refused with a reason, then closes, or authenticated. Only then does the ordinary hello begin.
---
sequenceDiagram
	participant S as Server
	participant B as Bridge
	S->>B: TCP connect, then TLS 1.3 handshake
	Note over S: Compare the bridge's public key hash with the pin. Hang up if different.
	S->>B: authenticate, with the password
	Note over B: Check the block list, then the password against the stored hash
	alt refused
		B->>S: refused, with a reason
		B--xS: close
	else accepted
		B->>S: authenticated
		S->>B: hello, and the session as today
	end
```

1. **TCP and TLS.** TLS 1.3 only, on both sides. The bridge presents a
   self-signed certificate; the server ignores every property of it except the
   public key.
2. **The pin.** The server hashes the bridge's public key (SHA-256 over the
   DER-encoded SubjectPublicKeyInfo) and compares it with the pin configured for
   that endpoint. A mismatch ends the connection before anything is sent, so a
   wrong bridge never receives the password.
3. **The password.** The server sends one JSON line:
   `{"type": "authenticate", "password": "…"}`.
4. **The answer.** The bridge replies with one JSON line, either
   `{"type": "authenticated"}` or `{"type": "refused", "reason": "…",
   "message": "…"}`, and on a refusal it closes the connection.

### 2.1 Refusals

| `reason` | When | What `message` says |
|---|---|---|
| `wrong-password` | The password does not match. | Only that. Never how many attempts remain. |
| `locked-out` | This address is blocked (2.3). | That it is blocked after repeated wrong passwords, and that a person at the machine must unblock it. |

#### A bridge in use refuses at the door — **amended in conversation, 2026-12-03**

**While a session is active, the bridge takes no other connection.** It
accepts each new one only to close it at once: on TLS **before the
handshake**, on the local endpoint before reading anything. No password is
read, so nothing counts towards a block, and the caller learns only that the
port answered and hung up. The person at the machine is told (2.4).

The first draft answered such a caller with a third refusal, `busy`, sent after
the password was accepted and naming who held the bridge. The live run showed
the cost: a second caller had to complete TLS and prove the password against a
machine that was not going to serve it, and a wrong one counted towards a
block of an address that was not attacking anything. The maintainer's ruling:
a bridge in use should not even accept another connection. `busy` is gone from
the contract, so `RefusalReason` has two values.

**The server recognises a door closed early.** A TLS dial whose handshake ends
because the bridge closed the connection, or a local dial closed before any
answer to `hello`, is reported as "the bridge closed the connection at once: it
is most likely in use by another session". It does not try the reader's next
endpoint, as it would after a connection that never opened: the bridge is
there, and busy. A pin mismatch is never reported this way; it fails the
handshake on the server's side, with its own message (4.6).

### 2.2 Timing

- **The TLS handshake and the `authenticate` line must both arrive within 10
  seconds of accepting**, or the bridge closes the connection. This bounds how
  long one silent caller can occupy the accept loop.
- **A session's lifetime is unchanged.** The heartbeat, the inactivity watchdog
  and the silence cap all apply exactly as over the pipe, and they are what
  rule 11 relies on.

### 2.3 Blocking — **amended in conversation, 2026-12-03**

1. **Five consecutive wrong passwords from one address block it.** A correct
   password resets that address's count to zero, so only five in a row block.
2. **A block lasts until a person removes it.** It never ends by itself, and
   it survives NVDA restarting: the blocked addresses are saved in a file of
   their own beside `config.ini` (3.2), with when each was blocked and when it
   last tried. The counts of wrong passwords short of five are kept in memory
   only, and a restart forgets them.
3. **A blocked address is refused `locked-out`** before its password is
   checked, every time, and each such attempt updates its last-attempt time.
4. **A block is always announced** to the person at the machine (2.4).
5. **A person unblocks an address** in the *Unblock addresses* dialog (3.4),
   which is the only way a block ends.

The first draft locked an address out for 60 seconds, doubling up to an hour,
in memory only, so a restart of NVDA forgot every lockout. The live run asked
how a person would undo one, and the maintainer's ruling replaced the timer
with a block that a person sees and lifts: an address that tried five wrong
passwords in a row has earned a human's attention, not a countdown, and a
countdown that a restart erases protects nothing.

### 2.4 Announcements — **amended in conversation, 2026-12-03**

NVDA tells the person at the machine about every connection from another
machine, and about **every failed attempt** at one, so they know whether
someone is trying to get in. The first draft announced only a lockout, so that
a scan could not make the machine chatter; the maintainer's ruling is that the
person must know someone is trying, and a throttle, not silence, is what keeps
a scan quiet.

| Event | NVDA says |
|---|---|
| A session from another machine starts | "Remote connection from 192.168.1.20" |
| That session ends | "Remote connection ended" |
| A wrong password | "Wrong password from 192.168.1.20" |
| An address is blocked (2.3) | "Blocked connections from 192.168.1.20 after 5 wrong passwords" |
| A connection from a locked-out address | "Refused a connection from 192.168.1.20: blocked" |
| A connection while a session is active (2.1) | "Refused a connection from 192.168.1.20: the bridge is in use" |
| A connection that fails before its password is checked: the handshake fails, or no `authenticate` line arrives within 10 seconds, or the line is not one | "Failed connection from 192.168.1.20" |

1. **Failed attempts are throttled per address**: after announcing one, the
   bridge stays quiet about that address's failures for 10 seconds. A block
   is announced regardless of the throttle, because it is the event the person
   most needs to hear and happens once per address until it is unblocked.
2. **Every failed attempt is logged** in NVDA's log at info level, announced or
   not, with its address and kind, so the log holds the full record the throttle
   keeps out of speech.
3. **The local endpoint is announced the same way when it is refused**: a
   second local caller while a session is active makes NVDA say "Refused a
   connection from this machine: the bridge is in use". A session over the local
   endpoint otherwise announces exactly what it does today.
4. All of these are spoken whether or not the bridge dialog is open, and in
   silent mode too: they go through the same live channel the session-start
   tones and persona line already use.
5. **They are spoken one at a time, in the order they happened** (3.6), with
   every other announcement that plays a cue and then speaks.

---

## Part 3 — the bridge (11.38a)

### 3.1 Connection modes

`ConnectionMode` keeps two members:

| Mode | Value in `config.ini` | Listens on |
|---|---|---|
| Named pipe (default) | `namedPipe` | `\\.\pipe\nvdaMcpBridge`, unchanged |
| TLS | `tls` | the configured address and port, TLS and a password |

`loopbackTcp` and `remoteTcp` are deleted. A `config.ini` that still says either
falls back to the named pipe through the path an unrecognised value already
takes: a warning in NVDA's log, and the dialog showing the mode it is now in.
Nobody had a password, so there is nothing to carry over.

### 3.2 What `config.ini` holds

The same file and section as today, `[nvdaMcpBridge]`, gains:

| Key | Meaning |
|---|---|
| `tlsAddress` | The address to bind. |
| `tlsPort` | The port to bind. |
| `passwordHash` | The Argon2id hash, as a PHC string. |

**None of the three has a default — agreed in conversation, 2026-12-03.** Where
the bridge listens on a network is a decision a person makes, so it is never
made for them. A key that is absent or invalid means TLS mode cannot start
(3.4), and `build_listener` refuses to build a TLS listener rather than
guessing. `protocol.DEFAULT_PORT` stops being a default for anything the NVDA
bridge listens on.

The hash is written by `cryptography`'s `Argon2id.derive_phc_encoded` and
checked by `verify_phc_encoded`, with **memory 19,456 KiB, 2 passes, 1 lane,
a 16-byte random salt and a 32-byte output**. The parameters travel inside the
PHC string, so changing them later breaks no stored hash.

**Where `Argon2id` is found — amended after Part 9's measurement.** NVDA is a
frozen build that bundles only the modules NVDA itself imports, so the public
`cryptography.hazmat.primitives.kdf.argon2` is absent from it, while the class
that module re-exports is present in the compiled binding. The leaf therefore
looks for `Argon2id` in two places, in order: the public module, then
`cryptography.hazmat.bindings._rust.openssl.kdf`. Both names are the same
class, a wrapper over OpenSSL's own `ARGON2ID`, so no cryptography is written
here. If **neither** resolves, the hasher reports itself unavailable and TLS
mode cannot start (3.4): Start and Set password both say *"this NVDA cannot
verify passwords"* — the failure is met in the dialog, never at the first
connection attempt. Other algorithms were weighed and declined in conversation
on 2026-12-03: `hashlib.scrypt` needs roughly 370 ms per check at OWASP's
recommended cost against Argon2id's 39 ms, too slow for every connection; a
`ctypes` binding to OpenSSL is code this project would own at the one place a
mistake accepts a wrong password; bundling `argon2-cffi` breaks hard
invariant 1. Every stored hash names its algorithm in its PHC prefix, so a
later change of algorithm migrates on the next correct password rather than
resetting anyone's.

**The password itself is never stored, logged or kept in memory** past the
moment it is hashed or checked.

### 3.3 The bridge's identity

- **Generated on first need**: when the dialog first shows TLS mode, or when
  the bridge first starts in it, whichever comes first.
- **An ECDSA P-256 key and a self-signed certificate over it**, valid for 20
  years. Expiry is irrelevant to the server, which checks only the key, so
  there is no renewal and the pin never changes on its own.
- **Stored as `key.pem` and `cert.pem` in `nvdaMcpBridge\tls\`**, beside
  `config.ini`, in the user's own NVDA configuration folder.
- **The pin** is `sha256=` followed by the SHA-256 of the DER-encoded
  SubjectPublicKeyInfo, in unpadded base64url: 43 characters after the prefix.
- **Deleting the folder makes a new identity**, which every paired server will
  then refuse, by design. There is no button for this in 11.38 (see Part 7).

### 3.4 The dialog

The connection mode choice offers **Named pipe** and **TLS**. With TLS
selected, these controls appear below it, in this tab order:

1. **Address** — an edit field, from `tlsAddress`, empty until a person fills
   it.
2. **Port** — an edit field, from `tlsPort`, empty until a person fills it. An
   edit field rather than a spin control, because a spin control always holds
   some number and so would be a default by another name.
3. **Password** — a read-only field saying "set" or "not set". Read-only rather
   than a label so that Tab reaches it — and an `ExpandoTextCtrl`, as NVDA's own
   dialogs use, because a single-line read-only `wx.TextCtrl` is **not** a tab
   stop (found live on 2026-12-03, when Tab skipped every read-only field).
4. **Set password… / Change password…** — a button, labelled by whether one is
   set. It opens a small dialog with *New password* and *Confirm password*, then
   OK and Cancel. On OK, if the two match and are not empty, the bridge hashes
   the password, stores the hash and discards the text. It never asks for the
   current password, because anyone at the keyboard can already delete the hash
   from `config.ini`. A new password applies to the **next** connection; a
   session already running continues.
5. **Key fingerprint** — a read-only field holding the pin, reachable by Tab
   like the password field, so a screen reader can review it character by
   character.
6. **Copy fingerprint** — copies the pin to the clipboard. Always enabled: the
   identity exists as soon as TLS is selected (3.3).
7. **Unblock addresses…** — opens the dialog below, whether the bridge is
   running or stopped. Always enabled, like every button here: an empty list is
   something to be told, not a reason to be unreachable.

#### The Unblock addresses dialog — **agreed in conversation, 2026-12-03**

1. **A list of the blocked addresses**, one row each, with three columns:
   *Address*, *Blocked* (when it was blocked) and *Last attempt* (the latest
   attempt from it, the refused ones included), both times in the machine's
   local time. Newest block first. The first row is selected when the dialog
   opens, so the arrow keys read the rows at once; with no address blocked the
   list holds no rows and NVDA reads it as empty.
2. **Unblock** — removes the selected address: the block is lifted at once,
   the file is rewritten, the row leaves the list, and the selection moves to
   the next row (or the previous one, if it was the last). **Disabled whenever
   the list is empty** — **amended in conversation, 2026-12-03**, after the live
   run: when the dialog opens with no row, and as soon as the last row is
   unblocked. When the last row goes, focus moves to the list before the button
   is disabled, so it is never left on a disabled button: the person hears the
   empty list, and Tab reaches Close. An Unblock that can do nothing is noise on
   the Tab path, while the empty list already tells the person there is nothing
   to unblock. The first draft kept it enabled and had it say "No address is
   blocked".
3. **Close** — closes the dialog; Escape does the same.

The list is read when the dialog opens. An address blocked while it is open
appears the next time it is opened.

**The bridge knows nothing about pairing** — amended in conversation on
2026-12-03, after the live run. The first draft had the dialog assemble a
*pairing string* (address, port and pin in one line) and, for `0.0.0.0`, ask
which of the machine's addresses to put in it. The maintainer's ruling: how a
server is told about a bridge is the server's concern, documented by the
server. The bridge shows what is its own — the address and port it was given,
and its fingerprint — and whoever runs the server enters them as the server's
README says (4.5).

**No button in this dialog is disabled to say "not yet"** — amended in
conversation on 2026-12-03, after the live run. Tab skips a disabled button, so
a screen reader user cannot find it, let alone learn why it is unavailable. The
first draft answered that with a read-only *Readiness* field before the
buttons; the maintainer replaced it with the pattern below, which tells the
person at the moment they act and puts them where the fix is. The one
exception is **Unblock** in the Unblock addresses dialog, disabled while its
list is empty (**amended in conversation, 2026-12-03**): it is not waiting for
anything the person can do from there, and the empty list already says so.

#### Validation — **agreed in conversation, 2026-12-03**

Each field is checked as it changes, and **a value is stored in `config.ini`
only once it is valid**, so the file never holds an address the bridge cannot
bind.

| Field | Valid when | Otherwise Start's message says |
|---|---|---|
| Address | An IPv4 or IPv6 literal (a host name is refused: a bind needs one exact address, and a name can resolve differently tomorrow) that is either `0.0.0.0` or one of this machine's own addresses, loopback included. | "not an IP address", or "this machine has no address …" |
| Port | A whole number from 1024 to 65535; lower numbers belong to well-known services. | "the port must be a number from 1024 to 65535" |
| Password | A hash is stored. | "set a password" |

The address check is a pure function over the machine's address list, which a
small leaf reads, so every rule above is unit-tested against a fake list.

**In TLS mode, Start refuses until all three are valid.** That is rule 3, and
the absence of defaults, enforced where the person meets them. Start is enabled
whenever the bridge is stopped; pressed with anything missing or invalid, it
shows one message listing every problem, and when that closes, focus is on the
control that fixes the first — the address, the port or Set password. On an
NVDA whose `cryptography` carries no `Argon2id` under either name of 3.2, Start
and Set password both say "This NVDA cannot verify passwords", which nothing in
the dialog can fix. The auto-start setting obeys the same rule: a bridge set to start with NVDA in
TLS mode, with any of the three invalid, logs why and stays stopped.

**The password fields are never pre-filled.** There is nothing to fill them
with, and fake characters would be read aloud as content.

#### The network warning — **agreed in conversation, 2026-12-04** (11.42)

Rule 7 of 1.2, where the person meets it. Starting the bridge in TLS mode by
hand shows a warning first, and nothing listens until the person presses
Continue.

**What it says.** One message, written for someone who has never thought about
it, and the same words wherever it appears:

> TLS lets another computer drive this one. Whoever has the bridge's password
> can press any key and type anything here, as you, and hear what NVDA says:
> that is full control of this computer while the bridge listens. Give the
> password only to people you trust, prefer a private network such as Tailscale
> or WireGuard to an open port, and stop the bridge when you are not testing.
> This add-on comes with no warranty; see its documentation.

**The dialog.** The message, then a **Don't show this again** checkbox, then
**Continue** and **Cancel**. Cancel is the default button and has the focus
when the dialog opens, so an Enter pressed out of habit starts nothing; Escape
is Cancel too. NVDA reads the message as the dialog's text when it opens.

- **Cancel** starts nothing, and the checkbox is ignored.
- **Continue** with the box clear starts the bridge, and the warning appears
  again at the next start.
- **Continue** with the box checked stores **the date** in `config.ini`, under a
  new key `tlsAcceptedOn` (`2026-12-04`, ISO 8601, in local time), and starts
  the bridge. While that key holds a valid date, no start by hand asks again. A
  value that does not parse is treated as absent and logged, so the warning
  returns rather than being skipped.

**Where the date is shown.** The TLS controls of 3.4 gain an eighth, after
Unblock addresses…: **Network warning**, a read-only `ExpandoTextCtrl` like
Password and Key fingerprint, saying *"accepted on 2026-12-04"* or *"shown
before every start"*. There is no button to take the acceptance back: deleting
`tlsAcceptedOn` from `config.ini` does it (Part 7).

**The three start routes.**

| Route | In TLS mode, nothing accepted | In TLS mode, accepted |
|---|---|---|
| The dialog's **Start** | The warning, after the validation of the table above and only if it passed. | Starts. |
| The agent layer's **S** | The same warning, opened as a dialog over whatever has focus: the person pressed S, so a person is there to answer it. Continue speaks *"Bridge listening on …"* as today; Cancel speaks *"Bridge not started"*. | Starts. |
| **Auto-start**, at NVDA load | Stays stopped, logs why, and says it: *"The bridge did not start automatically: its network warning has not been accepted. Start it once by hand to accept it."* | Starts, then **says so every time**: *"NVDA MCP bridge started automatically, listening on the network at {endpoint}. An agent connected to it, from this or another computer, can take full control of this computer; see the documentation to understand the risks."* |

The named pipe never shows the warning: it admits only its owner (1.2 rule 2),
so there is nothing to accept. **An automatic start on it is announced too** —
*"NVDA MCP bridge started automatically, listening on {endpoint}. An agent
connected to it can take full control of this computer; see the documentation."*
— because a bridge that started by itself is something the person should hear
about whatever it listens on (amended in conversation, 2026-12-04, after the live
check). A start by hand says nothing new: the person has just chosen it, and a
warning repeated at every Start teaches people to stop listening to it.

**Ticking "Start bridge automatically when NVDA loads" asks first** when the
connection mode selected in the dialog is TLS. It is the same dialog without the
checkbox, with one sentence added: *"Because the bridge will also start whenever
NVDA does, with nobody pressing Start, NVDA will listen on the network until you
stop it."* Continue keeps the box ticked and stores today's date in
`tlsAcceptedOn` if none is stored, because an automatic start has nobody to ask.
Cancel clears the box again. Ticking it in named-pipe mode asks nothing.

**Auto-start in TLS therefore always rests on a stored acceptance.** The one
way to reach "auto-start on, mode TLS, nothing accepted" is to tick the box in
named-pipe mode, then choose TLS and press Start with *Don't show this again*
clear. The next NVDA load refuses with the sentence above rather than listening
on nobody's say-so. That is a refusal at the cost of one start by hand, never a
listener nobody agreed to.

**The decisions are an entity, the dialog is a view.** Which of *start*, *ask
first*, *start and announce* or *refuse* applies, for which route, mode and
stored date, and whether ticking auto-start asks, are answered by
`TlsConsent`, a pure entity tested against every row of the table above. The
dialog, the layer and the load path only carry its answer out.

### 3.5 Accepting while a session runs

`BridgeServer` today runs each session on its accept thread, so nothing is
accepted until the session ends. From 11.38a:

- **The accept loop keeps running** and hands each established session to a
  session thread of its own.
- **A connection that arrives while a session is active** is closed at once
  (2.1) and reported as a failed attempt (2.4). On TLS that decision has to be
  taken **before the handshake**, which today happens inside the `TlsListener`
  leaf's `accept()`. So the leaf's accept splits in two: it returns an
  *arrival* that knows its peer address and can either complete the handshake
  or be closed untouched, and `AuthenticatingListener`, the layer holding every
  decision of Part 2, chooses which. On the local endpoint `BridgeServer` closes
  the extra connection itself, and it does the same for any TLS connection that
  completes authentication in the instant a session began, so no race lets a
  second session in.
- **`ServerStatus` gains the peer**: who holds the session, as "this machine" or
  the remote address. That is what the dialog's status bar shows.

**Failed attempts are reported, not announced, by the adapters.** The
authenticating listener and `BridgeServer` call one callback with the address
and the kind of failure (wrong password, blocked, in use, failed before the
password), and a second one when an address becomes blocked. `plugin.py`
logs every report, asks a pure throttle entity whether this address may be
announced now (2.4), and speaks the translated sentence. A block is announced
regardless of the throttle.

**Blocks are kept by a controller over a pure entity and a store.** The
`AuthLockout` entity keeps the counts and the blocked records and decides;
an `AddressBlocks` controller owns it together with a `BlockedAddressStore`
port, loads the saved blocks when it is built, and saves them after every
change — a new block, a refused attempt's new last-attempt time, an unblock.
The accept thread records attempts and the Unblock dialog runs on NVDA's main
thread, so `AddressBlocks` serialises every call with a lock. It is built once
by `plugin.py`, so it outlives any one listener, as the lockout did.

A store that cannot be read is logged and treated as empty, so a damaged file
never stops the bridge from starting; a store that cannot be written is
logged, and the block still holds in memory until NVDA restarts.

### 3.6 Announcements are spoken one at a time — **decided in conversation, 2026-12-03**

Four announcements play a cue — a beep, a second beep after a gap — and then,
after a second gap, speak straight to the synthesizer so that they are heard in
a silent session: the remote-connection and failed-attempt sentences of 2.4
(`plugin.py`, gap 200 ms), `announce` and the silence-cap notices
(`NvdaAnnouncer`, 160 ms), the session-start persona line (`NvdaSessionSignals`,
300 ms) and `askUser`'s question (`NvdaUserPrompter`, 160 ms). Each ran on timers
of its own and assumed it was alone.

**Measured on NVDA 2026.3.2:** an agent that connects from another machine and
calls `askUser` at once starts all three of its cues within 10 ms of each other.
The person heard the beeps overlap and the question **before** "Remote
connection from …": whichever cue had the shortest gap spoke first.

**The rule:** every cue-and-speak announcement goes through **one queue**, and
each starts only after the one before it has been **spoken**, in the order they
were triggered. The tones, gaps, words and the bypass of capture are unchanged.

1. **Spoken means the synthesizer said so.** NVDA's `synthDoneSpeaking`
   extension point is notified by every shipped driver when its queue drains
   (`synthDrivers/espeak.py` `_onIndexReached(None)`, `oneCore.py` `_processQueue`,
   `sapi5.py` `_onEndStream`), and it follows a direct `synth.speak()` as much as
   one from NVDA's speech manager, because it is the driver that notifies.
   **A cancelled utterance never reports done** — eSpeak's `stop()` makes its
   callback abort synthesis before the end-of-speech call — so
   `speech.extensions.speechCanceled`, which `cancelSpeech` notifies after it
   has cancelled the synthesizer, ends the announcement too: the person pressing
   Control to silence a long question has finished hearing it.
2. **A bound releases a queue the synthesizer never releases**, for a
   third-party driver that does not notify, or a signal lost any other way. It
   starts at the first beep and is the two gaps plus `5 s + 100 ms per
   character` of the words. A fixed bound would fire in the middle of a long
   `askUser` question on a synthesizer that works, which is the defect again;
   100 ms a character is slower than any speech rate a person is likely to use,
   so on a working synthesizer the bound is never what ends an announcement.
   Starting it at the first beep means a failure part-way through — a timer that
   never fires, a synthesizer that raises — cannot hold the queue either.
3. **No synthesizer means nothing to wait for**: the announcement ends when its
   words would have been spoken.
4. **Nothing is registered while the queue is empty**, which is hard invariant
   3: the two extension-point handlers are registered just before the words are
   handed to the synthesizer and unregistered when that announcement ends, by
   whichever signal ends it, and its bound is stopped then. The queue is idle
   whenever nothing is being announced, session or no session.
5. **What is queued plays, even after the session that queued it has ended.**
   The queue knows nothing of sessions: "Remote connection ended" and the failed
   attempts of 2.4 are queued with no session at all, and each announcement was
   true when it was made. A question queued behind another announcement by a
   session that then ends is still spoken; the bound of rule 2 is what limits it.
6. **A signal that arrives for an announcement that has already ended is
   ignored.** The handlers are notified on the synthesizer's thread and
   marshalled to NVDA's main thread, so one can arrive after the bound has
   ended its announcement; it must not end the next one.
7. **Everything runs on NVDA's main thread.** The callers already marshal with
   `run_on_main`, the timers fire there, and the leaf marshals the two
   notifications with `wx.CallAfter`, so the queue takes no lock.
8. **The tone pairs that speak nothing go through the same queue**, as cues
   with no words — the session-start pair when no persona is declared, and the
   descending session-end pair — so every sound the bridge makes plays in
   order. **Measured live in a silent session:** at teardown the end pair
   (660 then 440 Hz) overlapped the "Remote connection ended" cue (523 Hz twice). A cue
   with no words ends when its second beep has finished, `gap_ms + ms` after the
   first, and watches for nothing, so it needs no bound beyond that.
9. **When the plugin terminates, the queue drops everything**: `close()` clears
   the waiting cues, stops the playing cue's timers and unregisters the
   speech-end handlers, so an unloaded add-on leaves nothing behind.
10. **Every cue is logged, at info, with why it ended** — amended in
    conversation, 2026-12-03, at the maintainer's request. The words reach the
    synthesizer past `speak()`, so NVDA's log never records them, and without
    these lines "the person heard X before Y" cannot be checked. The queue logs
    a cue when it starts (its pitches and words, or that a cue waits for the one
    playing), when its words are handed to the synthesizer, and when it ends:
    the synthesizer finished, speech was cancelled, the bound passed, there was
    no synthesizer, its tones played, or the bridge closed. The leaf tells the
    queue which of its two signals arrived, so a cancel is not logged as a
    finish. **Measured on NVDA 2026.3.2 with the IBMTTS add-on's synthesizer:**
    in one run, connection, persona line and question each ended on their
    bound to within 10 ms, so `synthDoneSpeaking` never reached the queue,
    while in a run half a minute earlier it did. The queue depends on no
    driver: rule 2 kept the order there, and rule 10 is how that was seen.

**Honest limit.** A `synthDoneSpeaking` that NVDA's own speech triggers can
arrive just after this queue has handed its words over, and end the
announcement early. The next one may then beep while these words are still
being spoken — what happened before this rule, never worse — and its words
still queue behind them in the synthesizer, so the order holds.

---

## Part 4 — the server (11.38b)

### 4.1 Endpoints

- **`tls:<host>:<port>` is a new endpoint kind.** The host may be a name, an
  IPv4 address or a bracketed IPv6 address.
- **`tcp:` is no longer an endpoint kind.** A configuration that uses it fails to
  load with a message saying that plain TCP was removed and naming `tls:` and
  the `pair` command. `requireLoopback` is deleted with it: a `tls:` endpoint may
  name any host, because the pin and the password are now what protect it.
- **A `tls:` endpoint must carry a pin and a credential name.** One without
  either is a configuration error, reported when the configuration loads rather
  than when an agent connects.
- **`--reader` cannot declare a `tls:` endpoint.** The flag lives in the MCP
  client's configuration and in process listings, and it has no room for a pin
  or a credential. It says so and points at `pair`.
- **The shipped defaults lose `tcp:127.0.0.1:8765`** for both readers.

### 4.2 The configuration file

A reader's `endpoints` may now hold objects as well as strings:

```json
{
	"readers": [
		{
			"name": "lab-nvda",
			"endpoints": [
				{
					"address": "tls:192.168.1.20:8765",
					"pin": "sha256=Wq3h0Rk9…",
					"credential": "lab-nvda"
				}
			]
		}
	]
}
```

A string is shorthand for `{"address": "…"}` and stays valid for `local:`
endpoints.

### 4.3 The user configuration file

A new layer, loaded on every start when it exists, from the operating system's
own user configuration directory (Go's `os.UserConfigDir`):

| Host | Path |
|---|---|
| Windows | `%APPDATA%\screenreader-mcp\readers.json` |
| macOS | `~/Library/Application Support/screenreader-mcp/readers.json` |
| Linux | `$XDG_CONFIG_HOME/screenreader-mcp/readers.json`, or `~/.config/…` |

The layers, lowest to highest, each replacing whole readers by name exactly as
today:

1. the embedded defaults;
2. **the user configuration file** (new; absent is not an error);
3. the `--config` file;
4. `--reader` flags.

### 4.4 Credentials — **agreed in conversation, 2026-12-03**

The `credential` field is a **name**. The password is looked up, at connect
time, in this order:

1. **The environment variable `SCREENREADER_MCP_CREDENTIAL_<NAME>`**, with the
   name upper-cased and every character outside `A-Z0-9` turned into `_`. On a
   cloud or CI machine this is the primary route: the person puts the password
   into the platform's secret settings, the way an API key is provided, and the
   agent never sees it.
2. **The credentials file**, `credentials.json`, in the same directory as the
   user configuration file (4.3) and **separate from it**, mapping credential
   names to passwords. On POSIX the server refuses to read it when anyone but
   its owner can read it, and says how to fix that, as SSH does with a private
   key; on Windows it inherits `%APPDATA%`'s per-user permissions.

A credential found in neither fails the connection with a message naming the
credential, the variable that would supply it, and `pair`. **The password is
never logged**, and no error message contains it. The server reads it at the
moment of connecting and does not keep it for the session.

**Why the reader and its password live in different files.** `readers.json`,
holding the address and the pin, is not secret: it can be committed to a
repository and passed with `--config`, which is what an ephemeral cloud machine
needs, since its user configuration directory disappears with it. Only the
password needs handling, and it is kept where a copied or committed reader file
cannot carry it.

**The operating system's credential vault is not used.** It was considered and
set aside for 0.1.0, because it fails in exactly the setting this spec is for: a
headless Linux machine usually has no Secret Service, and a key-based SSH login
to Windows cannot reach Credential Manager (DPAPI needs the logon's password;
recalled rather than measured). A file readable only by its owner is the same
bar `~/.aws/credentials`, `~/.pgpass` and an unencrypted SSH key meet every day.
The vault may return later as an optional third source if a desktop user asks
for it.

### 4.5 The `pair` command

`screenreader-mcp pair <address>:<port> <fingerprint>`, run by a person in a
terminal, for example `screenreader-mcp pair 192.168.1.20:8765 sha256=Wq3h…`.
The address may also be written as the endpoint itself, `tls:192.168.1.20:8765`.

1. **Validates both arguments** as 4.1 validates a `tls:` endpoint and Part 5
   defines a pin, and refuses anything malformed.
2. **Connects and checks the pin** it was given. Pinning is in force from
   the very first connection, so there is no trust-on-first-use step to
   intercept.
3. **Asks for the password**, without echoing it.
4. **Authenticates for real**, so a wrong password fails now rather than in an
   agent's session. A bridge in use closes the connection before TLS (2.1), so
   `pair` cannot verify anything against it: it fails with the in-use message
   of 4.6 and writes nothing, and the person pairs again once the session ends.
5. **Asks for a reader name**, offering the bridge's reader identity (`nvda`)
   as the default, and refuses a name that would silently replace a reader it
   did not write without asking first.
6. **Writes the password** into the credentials file under that name, and
   **writes the reader** into the user configuration file, creating each if
   needed with owner-only permissions and preserving every other entry.

Two options adapt it to machines with nobody at a terminal:

- **`--password-stdin`** reads the password from standard input instead of
  asking, for provisioning scripts. Never from an argument: an argument shows up
  in process listings and shell history.
- **`--no-store`** verifies the password and writes the reader, but stores no
  password; it prints the name of the environment variable to set instead. Run
  on a person's own machine, it produces a `readers.json` that can be committed
  for a cloud machine whose password comes from the environment.

**`screenreader-mcp unpair <name>`** removes a reader from the user
configuration file and its password from the credentials file together, so a
removed reader never leaves its password behind.

After `pair`, the agent connects with `connect_reader("lab-nvda")` and never
sees the password. `pair` and `unpair` are terminal commands and nothing else:
no MCP tool reaches them (rule 6).

### 4.6 Errors an agent sees

`connect_reader` on a TLS endpoint can now fail in new ways, each with a
message that names the cause and the human's remedy:

| Cause | The message says |
|---|---|
| The pin does not match | The bridge's key changed or this is not the bridge that was paired; pair again only if the change is expected. |
| `wrong-password` | The stored password is wrong; run `pair` again. |
| `locked-out` | The bridge has blocked this machine after repeated wrong passwords, and a person at it must unblock the address in the bridge's Unblock addresses dialog; fix the stored password with `pair` first. |
| The bridge closed the connection at once: before the TLS handshake finished, or on the local endpoint before answering `hello` (2.1) | The bridge is most likely in use by another session, which it serves alone; try again when that session ends. |
| No credential | Which credential is missing, the environment variable that would supply it, and `pair`. |
| Credentials file readable by others | The file and the command that restricts it. |

---

## Part 5 — the fingerprint, and where the contract records it

The fingerprint is the pin of 3.3: `sha256=` and 43 characters of unpadded
base64url. Nothing in it is secret: it lets a server recognise the bridge, not
impersonate it, so it may be sent by chat or email with the address and port.

**`specs/wire/v1/protocol.md` gains a TLS section** carrying: the transport, the
pin's definition, the preamble of Part 2, the refusal reasons and the 10-second
bound. The preamble's two messages and the refusal are added to `protocol.py`
as dataclasses, so they reach `schema.json` and the generated Go binding like
every other wire shape, and the drift gate covers them. The pin gets **shared
test vectors** in `specs/wire/v1/`, read by both the Python and the Go tests,
so the two implementations cannot drift on the encoding. (A pairing-string
format was drafted here and removed with 3.4's amendment.)

---

## Part 6 — class/file layout

Paths under the bridge are relative to
`bridges/nvda/addon/globalPlugins/nvdaMcpBridge/`; under the server, to
`server/`.

### 6.1 Shared contract

| File | Change | Role and collaborators |
|---|---|---|
| `shared/screenreader_wire/protocol.py` | amended | Adds `AuthenticateRequest`, `Authenticated` and `Refused` (with `RefusalReason`, a `StrEnum` of `wrong-password` and `locked-out`) and their `from_dict` validation. Stays stdlib-only. |
| `specs/wire/v1/schema.json` | regenerated | From the above. |
| `bridges/voiceover/Sources/ScreenReaderWire/` | amended | The three shapes as hand-written Swift value types, with no behaviour, because `scripts/drift.py --swift` fails while any schema shape is missing from the Swift binding. The VoiceOver bridge does not use them until it implements TLS. |
| `specs/wire/v1/protocol.md` | amended | The TLS section of Part 5; the transport list becomes local endpoint and TLS; "never a routable interface" becomes rules 1 to 3. |
| `specs/wire/v1/tls-vectors.json` | added | Test vectors: SPKI bytes to pin. |

### 6.2 The NVDA bridge (11.38a)

**Added**

| File | Role | Collaborators |
|---|---|---|
| `domain/entities/key_pin.py` | entity: the `sha256=` pin, from SPKI DER bytes, formatting and comparing. Pure (hashlib, base64). | Built by the identity adapter; read by the dialog. |
| `domain/entities/auth_lockout.py` | entity: per-address counts of consecutive wrong passwords and the blocked records (2.3). Built from the saved blocks; `is_blocked`, `record_failure` (returning the new block on the fifth), `record_blocked_attempt`, `record_success`, `unblock`, `blocked()`. Takes times as arguments, so it reads no clock. Pure. | Owned by `AddressBlocks`. |
| `domain/entities/blocked_address.py` | entity: `BlockedAddress`, a frozen dataclass of the address, when it was blocked and its last attempt, as wall-clock epoch seconds. | Held by `AuthLockout`; loaded and saved by the store; listed by the dialog. |
| `domain/ports/blocked_address_store.py` | port: `load() -> list[BlockedAddress]`, `save(list[BlockedAddress])`. | Implemented by the adapter below and a fake. |
| `domain/controllers/address_blocks.py` | controller: owns `AuthLockout` and the store, loads at build, saves after every change, serialises calls with a lock (3.5). | Holds `Clock` (wall time), `BlockedAddressStore`, `Log`; built by `plugin.py`; used by the authenticating listener and the Unblock dialog. |
| `adapters/json_blocked_address_store.py` | adapter: the store as a JSON file, `blocked-addresses.json` beside `config.ini`, over the existing `ConfigFile` seam and its `TextConfigFile` leaf; a missing file is an empty list. | Built by `plugin.py`. |
| `views/unblock_dialog.py` | view: the Unblock addresses dialog of 3.4. | Built by `BridgeDialog`; calls `AddressBlocks`. |
| `domain/entities/failed_attempt.py` | entity: `FailedAttempt`, an `enum.Enum` of the kinds of 2.4 — wrong password, locked out, in use, failed before the password. | Reported by the authenticating listener and `BridgeServer`; read by `plugin.py`. |
| `domain/entities/attempt_throttle.py` | entity: `admit(address) -> bool`, true when nothing about that address was announced in the last 10 seconds, and then remembering that it now was (2.4). Pure. | Holds a `Clock`; built and asked by `plugin.py`. |
| `adapters/ports/arrivals.py` | seam: `Arrivals` (`open()`, `endpoint`, `accept() -> Arrival`, `close()`), and in the same file `Arrival`, a connection accepted and not yet touched: `peer`, `handshake() -> Transport` (raising `TimeoutError` on a failed or overrun handshake, as `accept()` did) and `close()` (3.5). | Implemented by `TlsListener` and a fake; used by `AuthenticatingListener`. |
| `domain/entities/tls_settings.py` | entity: validates an address, a port, the presence of a hash and whether passwords can be verified at all, against a list of this machine's addresses, and answers what is still missing (3.4). Pure (`ipaddress`). | Used by the dialog, `build_listener` and auto-start. |
| `adapters/ports/local_addresses.py` | seam: `addresses() -> list[str]`, this machine's own IP addresses. | Implemented by the leaf below and a fake. |
| `adapters/socket_local_addresses.py` | leaf: reads the machine's addresses through `socket`. | Built by `plugin.py`. |
| `adapters/ports/password_hasher.py` | seam: `available() -> bool`, `hash(password) -> str`, `verify(phc, password) -> bool`. | Implemented by the Argon2 leaf and a fake that can be made unavailable. |
| `adapters/argon2_password_hasher.py` | leaf: `cryptography`'s Argon2id, found under either name of 3.2, PHC-encoded, with the parameters of 3.2; `available()` is whether either name resolved. | Built by `plugin.py`. |
| `adapters/ports/tls_identity.py` | seam: `load_or_create() -> TlsIdentityFiles` (key path, cert path, SPKI DER). | Implemented by the leaf below and a fake. |
| `adapters/file_tls_identity.py` | leaf: generates the P-256 key and certificate with `cryptography`, writes and reads the two PEM files. | Built by `plugin.py`. |
| `adapters/authenticating_listener.py` | adapter: implements `Listener` over the `Arrivals` seam. Closes an arrival untouched while the bridge is in use; otherwise completes the handshake, reads the `authenticate` line within the deadline, consults `AddressBlocks` and `PasswordHasher`, writes the answer, and returns the transport or closes it, reporting every failure (2.4). Every decision of Part 2 lives here. | Built by `build_listener`; holds `Clock`, `BridgeConfig` (for the hash, read per connection), `PasswordHasher`, `AddressBlocks`, a query for whether a session is active, and the two callbacks of 3.5. |
| `views/password_dialog.py` | view: the New / Confirm password dialog. | Built by `BridgeDialog`; calls `PasswordHasher` and `BridgeConfig`. |
| `adapters/ports/cued_speech.py` | seam: `CuedSpeech` (`play(cue)` and `close()`, main thread only), and in the same file `Cue`, a frozen dataclass of the words (possibly none), the first tone's pitch, the tone length, the gap and the optional second pitch (3.6). | Implemented by `SerialCuedSpeech`; used by `NvdaAnnouncer`, `NvdaSessionSignals`, `NvdaUserPrompter` and `plugin.py`. |
| `adapters/serial_cued_speech.py` | adapter: implements `CuedSpeech` as the queue of 3.6 — plays one cue at a time, watches for the end of its speech only while its words are being spoken, ends it on that signal, on no synthesizer or on the bound, ignores a late signal, and starts the next; a cue with no words ends after its second beep; `close()` drops everything; logs each cue and why it ended (3.6 rule 10). Every decision of 3.6 lives here. | Holds the `CueOutput` seam and the `Log` port; built once by `plugin.py` and handed to all four callers. |
| `adapters/ports/cue_output.py` | seam: `CueOutput` — `beep(hz, ms)`, `call_later(ms, action)` returning a function that stops the timer, `speak(words) -> bool` (false when there is no synthesizer), `watch_speech_end(callback)`, whose callback is given a `SpeechEnd` (`FINISHED` or `CANCELLED`, an enum in the same file), and `stop_watching_speech_end()`. | Implemented by the leaf below and `tests/fakes/cue_output.py`, whose timers run on a virtual clock. |
| `adapters/nvda_cue_output.py` | leaf: `tones.beep`, `wx.CallLater`, `getSynth().speak()`, and one handler registered on each of `synthDriverHandler.synthDoneSpeaking` and `speech.extensions.speechCanceled`, each naming its `SpeechEnd`, marshalling to the main thread with `wx.CallAfter`. Holds the handler as a bound method, because extension points keep only weak references. | Built by `plugin.py`; used by `SerialCuedSpeech`. |

**Amended**

| File | Change |
|---|---|
| `domain/entities/connection_mode.py` | `LOOPBACK_TCP` and `REMOTE_TCP` deleted; `TLS = "tls"` added. |
| `domain/ports/bridge_config.py` | Gains get/set for `tlsAddress`, `tlsPort` and `passwordHash`, each `None` when absent, since none has a default. |
| `adapters/ini_bridge_config.py` | Implements them. |
| `adapters/tcp_listener.py` → `adapters/tls_listener.py` | Renamed; implements `Arrivals` rather than `Listener`: `accept()` returns an `Arrival` holding the raw socket, whose `handshake()` wraps it in an `ssl.SSLContext` (TLS 1.3 minimum, the identity's two files) within the deadline. Still a leaf: every decision is in the context it is handed or the layer above. |
| `adapters/socket_transport.py` | Unchanged behaviour; now also wraps an `SSLSocket`, which raises the same timeout. |
| `adapters/ports/transport.py` | Gains `peer: str`, "this machine" for the local endpoint or the remote address. Every `Transport` and fake implements it. |
| `adapters/build_listener.py` | Builds `AuthenticatingListener` over `TlsListener` for `TLS`; refuses, naming what is missing, unless `TlsSettings` says the address, port and hash are all valid and the hasher is available. |
| `adapters/bridge_server.py` | Accept loop and session thread separated (3.5); a connection arriving while a session is active is closed and reported as in use; `ServerStatus.peer`. |
| `plugin.py` | Builds the hasher and identity leaves and the `AttemptThrottle`; subscribes to server status, and receives the failed-attempt and block reports, for the announcements of 2.4; builds `AddressBlocks` over the JSON store and hands it to the listener and the dialog. |
| `views/bridge_dialog.py` | The controls of 3.4, stored through `TlsSettings` once valid; Start refuses through it, naming every problem and focusing the first; Copy fingerprint copies the pin; Unblock addresses… opens the Unblock dialog. |
| `buildVars.py` | Nothing to bundle: `cryptography` ships with NVDA. |
| `pyproject.toml` (bridge) | `cryptography==46.0.5` as a dev dependency, matching NVDA 2026.1, so the leaves run in tests. NVDA 2026.3.2 ships 50.0.2; both expose `Argon2id` under the binding name of 3.2. |
| `README.tpl.md`, `README.md` | "Connection modes" rewritten for TLS: what to give whoever runs the server. |
| `adapters/nvda_cue.py` | Deleted: its `cue_and_speak` becomes `SerialCuedSpeech` over `NvdaCueOutput` (3.6). |
| `adapters/nvda_announcer.py`, `adapters/nvda_session_signals.py`, `adapters/nvda_user_prompter.py` | Each takes the shared `CuedSpeech` in its constructor and plays its cue through it; tones, gaps and words unchanged. The tone pairs that speak nothing are played through it too, as cues with no words. |
| `plugin.py` (3.6) | Builds `SerialCuedSpeech(NvdaCueOutput(), NvdaLog())` once and hands it to the three adapters above and to its own announcements of 2.4; `terminate` closes it. |

**Tests**: one unit test module per added or amended file, mirrored as usual;
`tests/fakes/password_hasher.py`, `tests/fakes/tls_identity.py`,
`tests/fakes/arrivals.py` and `tests/fakes/cue_output.py`;
`tests/unit/adapters/test_serial_cued_speech.py`, which drives the queue on the
fake's virtual clock — no leaf, so no test for `nvda_cue_output.py`; and
`tests/integration/test_tls_session_roundtrip.py` (replacing
`test_socket_session_roundtrip.py`), which runs the **real** `TlsListener`,
`AuthenticatingListener`, Argon2 hasher and session stack over loopback with a
Python TLS client and a fake NVDA. It needs no NVDA, so it runs in CI, and it is
how 11.38a is tested before any server can dial it.
`tests/support/conformance_bridge.py` gains `--transport tls`, generating a
throwaway identity and password and printing the pin and password on its one
stdout line, and loses `--transport tcp`. It binds `127.0.0.1` on a port the
system chooses, which only test scaffolding may do: it builds `TlsListener`
directly and never goes through the dialog's validation.
`tests/integration/test_live_nvda_e2e.py` still dialled plain TCP after the
first cut of 11.38a and so always skipped (**amended in conversation,
2026-12-03**): it now dials the named pipe by default, and TLS when
`NVDA_MCP_LIVE_TLS` (`host:port`) and `NVDA_MCP_LIVE_PASSWORD` are set,
speaking the `authenticate` preamble before `hello` and checking
`NVDA_MCP_LIVE_PIN`, when set, through `KeyPin`. It is a live-NVDA module and
never runs in CI.

**Added by 11.42 — the network warning of 3.4**

| File | Role | Collaborators |
|---|---|---|
| `domain/entities/tls_consent.py` | entity: `TlsConsent`, a frozen dataclass of the stored acceptance date (`date \| None`), answering `before_start(mode, route) -> StartStep` and `asks_when_auto_start_ticked(mode) -> bool`. In the same file, `StartRoute` (`BY_HAND`, `AUTOMATIC`) and `StartStep` (`START`, `ASK_FIRST`, `START_AND_ANNOUNCE`, `REFUSE`), both `enum.Enum`. Pure: it is handed the date and reads no clock. | Built from `BridgeConfig` by the bridge dialog, the agent layer and the load path in `plugin.py`. |
| `views/tls_warning_dialog.py` | view: the warning dialog of 3.4, in its two forms — before a start, with *Don't show this again*, and before ticking auto-start, without it and with the added sentence. On Continue it stores today's date through `BridgeConfig` when it should, and returns whether the person continued. | Built by `BridgeDialog` and by `plugin.py`'s agent layer; writes `BridgeConfig`. |

**Amended by 11.42**

| File | Change |
|---|---|
| `domain/ports/bridge_config.py` | Gains `get_tls_accepted_on() -> date \| None` and `set_tls_accepted_on(day: date)`. |
| `adapters/ini_bridge_config.py` | Implements them over the key `tlsAcceptedOn`, an ISO date; a value that does not parse is logged and read as `None`. |
| `views/bridge_dialog.py` | Start asks `TlsConsent` after the validation passes and shows the warning when told to; ticking auto-start in TLS shows its form of the warning and clears the box on Cancel; the Network warning field is the eighth TLS control. |
| `plugin.py` | The agent layer's S shows the warning when `TlsConsent` says to ask; the load path refuses or announces as the table of 3.4 says, speaking through `_say_to_the_person`, which is heard in silent mode too. |

**Tests for 11.42**: `tests/unit/domain/entities/test_tls_consent.py`, one test
per row of 3.4's table and per mode of the auto-start tick;
`tests/unit/adapters/test_ini_bridge_config.py` gains the round trip, the
absent key and the unparsable value; `tests/fakes/bridge_config.py` implements
the pair. The two views and `plugin.py` are the NVDA edge and are checked by the
live checklist in the PR body, as every dialog in this spec is.

### 6.3 The server (11.38b)

**Added**

| File | Role | Collaborators |
|---|---|---|
| `domain/entities/key_pin.go` | entity: the pin, parsed and compared against SPKI DER. | Used by the TLS leaf's verification callback and by `pair`. |
| `domain/ports/credential_store.go` | port: `Lookup(name) (string, error)`, `Store(name, secret) error`, `Delete(name) error`. | Implemented by the adapter below and a fake; used by the authenticator, `pair` and `unpair`. |
| `adapters/credentials/store.go` | adapter: the environment-then-file order of 4.4, the variable-name mangling, the permission check and the JSON shape of the file. | Holds the environment and file seams. |
| `adapters/credentials/ports/secret_file.go` | seam: read and atomically write one file, and report whether anyone but its owner can read it. | Implemented by the leaf below and a fake. |
| `adapters/credentials/os_secret_file.go` | leaf: the real file, written with owner-only permissions and renamed into place. | Built by wiring. |
| `adapters/bridge/tls_transport.go` | leaf: `crypto/tls` dial, TLS 1.3 minimum, standard verification off and replaced by one callback that checks the pin. | Built by `endpoint.go`. |
| `adapters/bridge/authenticator.go` | adapter: sends `authenticate` and reads the answer over the `Transport` seam, turning each refusal into the error of 4.6. | Holds `CredentialStore`; used by the TLS dialer. |
| `config/user_file.go` | adapter: locates, reads and atomically rewrites the user configuration file, preserving other readers. | Used by `Load` and by `pair`. |
| `domain/controllers/pair.go` | controller: the `pair` use case of 4.5, including `--password-stdin` and `--no-store`. | Ports: a `Terminal` (prompt, read secret, read standard input, confirm), `CredentialStore`, a probe that dials and authenticates, and a `ReaderConfigWriter`. |
| `domain/controllers/unpair.go` | controller: removes a reader and its credential together. | Ports: `CredentialStore`, `ReaderConfigWriter`. |
| `domain/ports/terminal.go`, `domain/ports/reader_config_writer.go` | ports for the above. | Terminal leaf in `adapters/terminal/`, using `golang.org/x/term` to read without echo. |
| `cmd/screenreader-mcp/pair.go` | edge: the `pair` and `unpair` subcommands' flag parsing and wiring. | Builds the controllers. |

**Amended**

| File | Change |
|---|---|
| `domain/entities/endpoint.go` | `TransportTLS` added, `TransportTCP` deleted; `Endpoint` gains an optional `Pin` and `Credential`. |
| `adapters/bridge/endpoint.go` | `DialerFor` builds the TLS dialer; `requireLoopback` and the TCP branch deleted. |
| `adapters/bridge/handshake.go` | Recognises a door closed early (2.1) — a TLS handshake ended by the bridge closing, or a local connection closed before any answer to `hello` — reports it with the in-use message of 4.6, and tries no further endpoint. |
| `adapters/bridge/closed_at_once.go`, `closed_at_once_windows.go`, `closed_at_once_posix.go` | Added: `ClosedAtOnceError` and the classification of a handshake the peer ended — end of file, or a reset or abort whose errno differs by platform, hence the build-tagged pair. A pin mismatch is returned unchanged before anything is classified. Caught in the TLS leaf as well as in `handshake.go`, because `pair` dials the leaf directly. |
| `adapters/bridge/tls_transport.go` | The TCP dial and the TLS handshake become two steps under one deadline, so a connection that never opened still moves to the next endpoint while one the bridge closed during the handshake, or reset during the connect itself, is reported as closed at once. Amended after macOS CI: there, a listener that accepts and resets at once can fail the connect with ECONNRESET, which is the bridge closing the door, not a connection that never opened; a refused connection still moves on. |
| `adapters/bridge/authenticator.go` | The `locked-out` message of 4.6. |
| `adapters/bridge/pairing_probe.go`, `domain/ports/pairing_probe.go` | The busy answer is gone: a bridge in use fails the probe with the in-use error, and `pair` writes nothing (4.5). |
| `config/loader.go` | Object-form endpoints; the user file layer; the `tls:` validation of 4.1. |
| `config/defaults.json` | `tcp:` endpoints removed. |
| `cmd/screenreader-mcp/main.go` | Subcommand dispatch for `pair` and `unpair`; the `--reader` help text loses its `tcp:` example. |
| `wiring/wiring.go` | Builds the `CredentialStore` adapter over the environment and the credentials file, and passes it to the dialer factory. |
| `adapters/wire/wire.gen.go` | Regenerated. |
| `README.md` (server) | The shipped endpoints, the user file, credentials and `pair`. |

**Tests**: mirrored unit tests for each file; `tests/integration/connect_over_loopback_test.go`
becomes `connect_over_tls_test.go`, against a Go test bridge with a throwaway
identity; `tests/conformance/real_bridge_session_test.go` runs its whole session
over **`tls`** instead of `tcp`, against the real Python bridge, on every host —
so TLS and the preamble are conformance-tested everywhere CI runs, including
the Linux job that had only TCP;
`tests/conformance/real_swift_bridge_session_test.go` drops its TCP run and keeps
the local endpoint.

### 6.4 Elsewhere

| File | Change |
|---|---|
| `AGENTS.md` | "What this is" describes the TLS hop; the transport sentence in the chain changes. |
| `ROADMAP.md` | Entry 11.38, and a lane 3 entry for the VoiceOver bridge (below). |

**The VoiceOver bridge keeps its loopback TCP listener until a lane 3 entry
removes it.** After 11.38b no server dials it, so it is harmless meanwhile, and
lane 3 has a PR open. The lane 3 entry deletes `TCPListener`, its tests and the
`ConnectionMode` member; TLS for VoiceOver is a later entry of its own.

---

## Part 7 — what is deliberately not built

- **A "reset identity" button.** Deleting `nvdaMcpBridge\tls\` does it, and the
  README says so. A button would be one more way to break every pairing by
  accident.
- **A button to take the network warning's acceptance back** (11.42).
  Deleting `tlsAcceptedOn` from `config.ini` does it, and the README says so.
- **A CLI to hash a password for hand-written `config.ini` files.** The dialog
  sets it. Unattended lab machines provisioned by script are a later need.
- **More than one reader held at a time**, `wait_for_event`, and the remote
  front hop: later entries, under the rules of Part 1.
- **TLS for the VoiceOver bridge**, and any change to how it is released.
- **IPv6 binding on the bridge.** `0.0.0.0` is IPv4. The validation of 3.4
  accepts an IPv6 literal that belongs to the machine, but `::` is not offered
  as "all interfaces", and nothing is tested or promised for IPv6 in 11.38.
- **The operating system's credential vault**, as an optional third source
  (4.4).
- **A command for the server to ask the bridge to stop listening** — agreed in
  conversation, 2026-12-03, as later work. Today only a person at the machine
  can stop the bridge. Together with the next item, it is what makes an exposed
  port tolerable: a bridge listens only while someone is actually testing.
- **Exposing a bridge to the internet.** Reaching a machine on a home network
  from a cloud machine needs a route there. A private network such as Tailscale
  or WireGuard is the recommendation. Forwarding a router port works and is
  defensible with TLS, the password and blocking, if it is limited by source
  address at the router or firewall and the bridge is stopped when not in use;
  the setup documentation says so. Nothing in 11.38 restricts by source address
  itself.

## Part 8 — honest limits

- **The pin protects the password only if the fingerprint was right.** It is
  copied from the bridge's own dialog, usually over RDP or NVDA
  Remote's clipboard. If that copy is tampered with, the attacker's key is
  pinned. That is the same trust every SSH `known_hosts` entry rests on.
- **A password is only as strong as the human chose.** Argon2id slows guessing
  against a stolen `config.ini`, and blocking stops guessing from any one
  address after five tries; neither rescues `password`, and an attacker with
  many addresses gets five guesses from each.
- **On the server's side the password is protected only by file permissions**
  or by the environment it was put in. Any program running as the same user can
  read it, and a stolen disk or backup carries it. That is the bar SSH keys meet,
  and the reason the vault may return as an option.
- **The person at the machine is told, not asked.** Rule 10 announces a remote
  connection; it does not let them veto it. Being asked would make unattended
  use impossible, and the password is the consent.
- **Windows asks about the firewall once.** The first time NVDA listens on a
  network address, Windows shows its "allow access" prompt for `nvda.exe`, which
  needs administrator rights to answer. The README says so before the user
  meets it.

## Part 9 — before any code: one measurement

**`cryptography`'s Argon2id must work inside a running NVDA 2026.1**, not only in
the dev environment: it depends on the OpenSSL that NVDA's build links. The
first commit of 11.38a runs `derive_phc_encoded`, `verify_phc_encoded` and the
P-256 certificate generation from NVDA's Python console, and records the result
here. If Argon2id is unavailable there, this spec comes back to conversation
before anything else is written; it does not silently fall back to another
algorithm.

**Measured 2026-12-03, NVDA 2026.3.2** (the running copy, newer than the
2026.1 reference checkout), from NVDA's Python console (`sys.frozen ==
"windows_exe"`):

| Check | Result |
|---|---|
| Python | 3.13.17, 64-bit |
| `ssl` | OpenSSL 3.5.9 |
| `cryptography` | 50.0.2, bundling OpenSSL 4.0.3 |
| `from cryptography.hazmat.primitives.kdf.argon2 import Argon2id` | `ModuleNotFoundError`: the `kdf` package is not in `library.zip` |
| `cryptography.hazmat.bindings._rust.openssl.kdf.Argon2id` | present; derive 39.1 ms at the parameters of 3.2, the right password verifies, a wrong one raises `InvalidKey` |
| `hashlib.scrypt`, N=2^15, r=8, p=1 | 122.3 ms |
| `hashlib.pbkdf2_hmac`, SHA-256, 600,000 iterations | 248.2 ms |
| P-256 key and 20-year self-signed certificate | generated |
| Pin of the generated key | 43 characters after `sha256=` |
| TLS 1.3 handshake on loopback, client pinning the server's SPKI | `TLSv1.3`, pin matches, a line round-trips |

The same script in the development environment (Python 3.13.12, `cryptography`
46.0.5) passed every check through the public module: derive 30.9 ms, verify
31.5 ms. The spec came back to conversation as this Part requires, and 3.2
records the outcome: Argon2id stays, found under either name.

## Part 10 — live checklist (11.38b's PR body)

Run with NVDA 2026.1 on one machine and the server on another; if only one
machine is available, the server dials the bridge's own LAN address, which
still crosses the network stack, and the PR body says which was used.

- [ ] Selecting TLS in the dialog shows an empty address, an empty port,
      "Password: not set" and the fingerprint, and each, the Set password and Copy
      fingerprint buttons included, is reachable by Tab.
- [ ] With nothing filled, Start's message lists the address, the port and the
      password as missing, and focus then lands on the address field.
- [ ] A host name, an address this machine does not have, and port 80 are each
      refused by name in Start's message, focus lands on the field at fault, and
      none of them reaches `config.ini`.
- [ ] Setting a password changes the status to "set" and the button to Change
      password; `config.ini` holds a PHC string and no password.
- [ ] With all three valid, Start starts the bridge, and Copy fingerprint puts
      the fingerprint on the clipboard.
- [ ] `pair` with the address, port and copied fingerprint, the right password and a reader name
      succeeds, and writes `readers.json` and `credentials.json`, the latter
      readable only by its owner.
- [ ] With `credentials.json` removed and the environment variable set instead,
      `connect_reader` still connects.
- [ ] `unpair` removes the reader and its credential together.
- [ ] `connect_reader` with that name connects; NVDA says "Remote connection
      from …"; `disconnect_reader` makes it say "Remote connection ended".
- [ ] A second server connecting while the first holds the bridge is closed
      before TLS; it reports the bridge as most likely in use, and NVDA says
      "Refused a connection from …: the bridge is in use".
- [ ] A wrong password makes NVDA say "Wrong password from …", and a second
      within 10 seconds is logged but not spoken.
- [ ] Five wrong passwords block the address, NVDA announces it with the
      wrong-password count, and an attempt with the right password is then
      refused `locked-out`, with the server's message naming the Unblock dialog.
- [ ] Four wrong passwords, then the right one, then four more do not block:
      the right password reset the count.
- [ ] Restarting NVDA keeps the block: the Unblock dialog lists the address
      with when it was blocked and its last attempt, in local time.
- [ ] Unblock removes the row, and the next attempt with the right password
      connects. Unblocking the last row puts focus on the empty list and Tab
      then reaches Close; opened with nothing blocked, Unblock is disabled and
      Tab goes from the list to Close.
- [ ] Pulling the network cable during a silent session restores speech within
      the watchdog's bound.
- [ ] Deleting `nvdaMcpBridge\tls\` and restarting the bridge makes the server
      refuse with the pin-mismatch message.
- [ ] Windows Firewall's prompt appeared on first listen, as the README warns.

## Open questions

None. The two this draft first carried were settled in conversation on
2026-12-03: the bind address and port have **no default** (3.2, 3.4), and the
server keeps passwords in the **environment or a credentials file** rather than
the operating system's vault (4.4), so it gains `golang.org/x/term` and no
credential library.
