# screenreader-mcp — the server

The program your MCP client launches. It speaks **MCP over stdio** to the client
and **JSON lines** to one screen-reader bridge over a **local endpoint** — a
named pipe on Windows, a Unix domain socket on macOS and Linux — or, for a
bridge on another machine, over **TLS with a password**.

**This gives an AI agent full control of your computer.** Through the bridge,
the agent can press any key and type anything, as you: open programs, read,
change or delete your files, send messages, install software. It does whatever
it is instructed to do — by you, or by anything it reads that manages to
instruct it, such as a web page, a document or an email. Use it only with an
agent and instructions you trust, watch what it does, and stop the bridge when
you are not using it.

For what the tools do, see the [project README](../README.md). This document is
about running and configuring the server itself.

The server contains **no knowledge of any particular reader**. There is no NVDA
branch in it. Which reader answered, what version it is, the machine it runs on,
and which features it offers all arrive in the `hello` handshake. A second reader ships as a bridge, not as a
change here.

## Get it

From the newest `screenreader-mcp` release on the [Releases page](https://github.com/marlon-sousa/screen-readers-mcp/releases),
download the archive for your system: a zip for Windows, a tar.gz for Linux and
macOS, each for x64 or Arm. `SHA256SUMS.txt`, beside them, lists the checksum of
every archive.

Extract it into a folder of your choice. It holds the program,
`screenreader-mcp.exe` on Windows and `screenreader-mcp` elsewhere, with its
README and licence. The program is statically linked: one file, with no runtime
to install. To upgrade, extract a newer archive over it.

The programs are not signed, so the first time you run one, Windows and macOS
may warn that they do not know it. On macOS, allow it once in **System Settings
→ Privacy & Security**, or remove the quarantine mark with
`xattr -d com.apple.quarantine screenreader-mcp`.

## Register it with a client

For Claude Code, user-wide:

```sh
# Windows
claude mcp add --scope user screenreader -- C:\path\to\screenreader-mcp.exe
# macOS / Linux
claude mcp add --scope user screenreader -- /path/to/screenreader-mcp
```

Any MCP client works the same way: it launches this executable and talks to it
over stdio. **No arguments are needed** — the binary ships knowing where our
bridges listen.

## Updates

Each time it starts, the server asks the project site, in the background and
for at most five seconds, whether a newer version is published. It never waits
for the answer. When `connect_reader` opens a session, its result says so if a
newer server, or a newer bridge for the reader that answered, has been
published: a sentence at the end of the summary, and an `updates` list. Nothing
is said when everything is current or the question went unanswered.

Only a version that works with what is running is offered: one that speaks the
same wire protocol version, and a pre-release only to someone already running
one. The server never installs anything; replacing it is yours to do.

To ask from a terminal:

```sh
screenreader-mcp check-update
```

To turn the check off, start the server with `--no-update-check`, or set the
environment variable `SCREENREADER_MCP_NO_UPDATE_CHECK` to anything. The list it
reads is `https://marlon-sousa.com/screen-readers-mcp/releases.json`.

## The tool list is a constant; what the tools can DO is not

**Every tool is advertised from the moment the process starts.** Twenty-seven of
them, the same twenty-seven before a session, during one and after it. Connecting
publishes nothing new and disconnecting withdraws nothing. There is no
`tools/list_changed` notification, because nothing changes.

What a session changes is what those tools can **do**. Four of them —
`list_readers`, `connect_reader`, `disconnect_reader` and `status` — work with
no reader at all. The rest are **gated**: each needs one **feature** — a dotted
name such as `query.braille` or `input.keys` — and it refuses until a reader is
connected *and* listed that feature in its handshake. `run_sequence` is the one
exception: it is gated by the features its steps need. The refusal says which
of the two is missing, so "no session yet" and "this reader does not offer
that" are different answers rather than the same silence. Every gated tool's
description opens with the precondition, naming its feature, so an agent
reading the list learns what a tool needs before it calls it.

The features, and which tools each one gates:

| Feature | Tools |
|---|---|
| `input.keys` | `press_gesture` |
| `input.text` | `type_text` |
| `interact.announce` | `announce` |
| `interact.ask` | `ask_user`, `wait_for_user_reply` |
| `interact.listen` | `listen_to_user` |
| `query.speech` | `get_speech`, `get_last_speech`, `get_next_speech_index`, `wait_for_speech`, `wait_for_speech_to_finish` |
| `query.braille` | `get_braille` |
| `query.focus` | `get_focus_info` |
| `query.state` | `get_state` |
| `query.config` | `get_config` |
| `query.log` | `get_log`, `get_log_position`, `wait_for_log` |
| `query.page` | `get_document_snapshot` |
| `query.guidance` | the `screenreader://reader-guidance` resource |
| `controlScreenReader.state` | `set_state` |
| `controlScreenReader.config` | `set_config` |
| `controlScreenReader.logLevel` | `set_log_level` |

The NVDA bridge lists all sixteen.

### What a failed call carries

A tool that fails answers with two text blocks. The first is a sentence, for
reading. The second is JSON, for branching on without matching the wording:
`{"error": "<code>", …}`, with that code's details beside it.

| Code | Details | When |
|---|---|---|
| `featureNotOffered` | `feature` | The connected reader did not list the feature the call needs. Nothing was sent. |
| `notConnected` | — | No reader is connected. |
| `userIsTyping` | — | The person at the machine is writing a message to the agent (see below). |
| `listenFirst` | — | The person has sent a message the agent has not read yet. |
| `invalidGesture` | `gesture`, `reason` | The bridge refused a key it cannot press, and pressed nothing. |
| `failed` | — | Anything else; the sentence says what. |

A constant list is correct across a session; what it cannot do is stay correct
across an **upgrade**. The names do not change, but a tool's **schema** can, and a
client holding yesterday's copy will not send a parameter it does not know about
— which fails typed, or does not fail at all. When you suspect that, read
`screenreader://tools`: a resource is served live and is never cached, so it
describes the build actually running.

The capture mode, the persona and the reader's log level are **fixed for the
session** at `connect_reader` and cannot be changed without reconnecting. That
is why there is deliberately no `--capture-mode`, `--persona` or
`--reader-log-level` flag: those are decisions belonging to the agent that knows
what a given session is for, not to whoever installed the binary.

## When the person speaks first

A reader that lists the `interact.listen` feature lets the person at the machine
stop the agent at any moment and send it a message, without ending the session.
From the moment they open the message dialog, every tool that reaches the reader
is refused with "The user is typing a message to you. Wait for it with
listen_to_user."; once they have sent, with "First, listen to the message the
user has sent, with listen_to_user." The server chooses those words from the
bridge's error code, never from its message, and the JSON block after them
carries `userIsTyping` or `listenFirst`. `status`, `disconnect_reader` and
`wait_for_user_reply` are never refused, and neither is `listen_to_user`, which
is the way out.

`listen_to_user {timeout?}` returns waiting messages at once, and otherwise
waits until one arrives or the timeout passes: 60 seconds by default, up to
3,600, and 0 to read without waiting. The bridge never holds the request. The
server waits instead, pinging every half second while it does and reading the
moment the bridge says a message is there, so other tools keep working beside a
waiting listen. It also reads every 30 seconds, because a read counts as
activity for the bridge's inactivity watchdog and a ping does not: an agent
whose only contact with the reader is a long listen keeps its session.

Only the NVDA bridge lists `interact.listen` today. On a reader without it the
tool is refused with `featureNotOffered`, as any other gated tool is.

### Staying reachable while the agent works

The pattern the guidance recommends is a **background listen**: right after
connecting, the agent starts `listen_to_user` with a long timeout, and starts a
new one each time it returns. In Claude Code, a tool call still running after
the auto-background threshold moves to the background, and when the person
presses Send the call returns and the agent is notified at once, even in the
middle of other work.

The threshold is two minutes by default, which is too long for this: until it
passes, the listen blocks the agent. It is set in milliseconds by
`CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS`, and a few seconds suits it, for example
`5000`, in the environment Claude Code starts in or under `env` in its
`settings.json`. It is your setting and it changes every MCP tool, not only this
one, so this server documents it and never sets it.

A client without auto-backgrounding blocks on a long listen, so the guidance
tells agents there to use a short timeout instead. Either way the floor holds:
an agent that never listens is still stopped at its next action on the reader.

## Resources

Alongside the tools, the server publishes six documents a client can read.
Four are static or server-owned and readable at any time; two need a live
session, because the reader is what fills them in.

| Resource | What it holds |
|---|---|
| `screenreader://guidance` | How to drive a screen reader: the personas and their full profiles, the loop, and what a successful call does and does not prove. Static, so it can be read **before** connecting. |
| `screenreader://tools` | Every tool in this build, with the feature that gates it and the shape of its input and result. Served live and never cached, which is what makes it the answer to "is my client's copy of the surface current?". |
| `screenreader://key-notation` | How to write a key for `press_gesture`: every key name the platform accepts, its other spellings, and the names refused with a correction. For the connected reader's platform, or for every platform when nothing is connected. |
| `screenreader://info` | The connected reader, its version, the machine it runs on (operating system and version, the reader's language, the keyboard layout), the capture mode, the persona, the features it listed with what each means, and whether a human is expected at that machine. Re-readable at any time, which is the point: everything here was true at connect and is still true, so an agent that has lost its context recovers it here instead of reconnecting. |
| `screenreader://reader-guidance` | The connected reader's own account of the stance you declared — which of *its* commands the stance may use, and which reach past focus and are out of bounds. Needs a session, and needs the reader to have listed the `query.guidance` feature; a bridge with no reader-specific instruction to give simply leaves it out. |
| `screenreader://session-record` | What this session has done, from the server's own traffic. |

## Flags

| Flag | Meaning |
|---|---|
| `--reader name=spec` | Repeatable, highest precedence. One endpoint for a reader, e.g. `nvda=local:nvdaMcpBridge`. Repeating a name adds an endpoint to that reader, in order. A `tls:` endpoint cannot be given here: it needs a pin and a credential, so it is added with `pair`. |
| `--config <path>` | A JSON file replacing or extending the embedded defaults, per reader. |
| `--print-default-config` | Print the embedded defaults and exit — redirect it to a file and edit it. |
| `--version` | Print the version and exit. |
| `--verbose` | Log debug detail to stderr. |

## The shipped endpoints

No arguments are needed because the binary ships knowing where our bridges
listen, in `config/defaults.json`, embedded at build time. Its entry for NVDA is:

```json
{
  "readers": [
    {
      "name": "nvda",
      "endpoints": [
        "local:nvdaMcpBridge"
      ]
    }
  ]
}
```

`local:<name>` is a **name**, not a path, and that is why one shipped default
works on every host: the name resolves to `\\.\pipe\<name>` on Windows and to
`$XDG_RUNTIME_DIR/screenreader-mcp/<name>.sock` — or
`~/.screenreader-mcp/<name>.sock` when `XDG_RUNTIME_DIR` is unset — on macOS and
Linux. A full path is accepted in its place if you want a different location.
`pipe:` is still read as a spelling of `local:`, so an older config file keeps
working; what the server prints back is always `local:`.

A reader may have more than one endpoint. `connect_reader` takes a **reader**,
tries that reader's endpoints in the declared order, and reports which one
answered. A bridge that answers with a refusal, a protocol mismatch or the wrong
key ends the attempt there, because trying the next endpoint would bury that
answer.

There is no plain `tcp:` endpoint: a configuration that has one fails to load,
and the message points at `tls:` and `pair`.

## Where the readers come from

The reader set is built from four layers, lowest first. Each replaces whole
readers by name, so a higher layer can remove a shipped endpoint:

1. the embedded defaults above;
2. **your own `readers.json`**, in the operating system's user configuration
   directory — absent is not an error;
3. the `--config` file;
4. `--reader` flags.

| Host | Your configuration directory |
|---|---|
| Windows | `%APPDATA%\screenreader-mcp\` |
| macOS | `~/Library/Application Support/screenreader-mcp/` |
| Linux | `$XDG_CONFIG_HOME/screenreader-mcp/`, or `~/.config/screenreader-mcp/` |

An endpoint is a string, or an object when it needs more than an address:

```json
{
  "readers": [
    {
      "name": "lab-nvda",
      "endpoints": [
        {
          "address": "tls:192.168.1.20:8765",
          "pin": "sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs",
          "credential": "lab-nvda"
        }
      ]
    }
  ]
}
```

A `tls:` endpoint must carry both a `pin` and a `credential`, or the
configuration fails to load. Its host may be a name, an IPv4 address or a
bracketed IPv6 address, and its port is from 1024 to 65535.

## A reader on another machine

The bridge, not the server, decides to listen on a network, and only a person at
that machine can turn it on. Its dialog then shows three things to take to the
machine that runs the server: the **address** and **port** it listens on, and
its key **fingerprint**, which its Copy fingerprint button puts on the
clipboard. Before it first listens, the bridge warns the person there what that
grants, and starts only if they continue.

**The password is control of that computer.** A session presses keys and types
text on the reader's machine as the user running the reader, so whoever holds
the password can do anything that user can. On the machine that runs this server
the password sits in `credentials.json` or in an environment variable, readable
by any program running as you, and carried by any backup of that file. Keep it
out of shared configuration and repositories, and run the server only on a
machine you trust as much as the reader's.

The fingerprint looks like this:

```text
sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs
```

None of the three is secret: they say where the bridge is and which key it
holds, so they may be sent by chat or email. If the bridge listens on
`0.0.0.0`, use whichever of that machine's addresses the server can reach. On
the machine that runs the server, in a terminal, run
`screenreader-mcp pair <address>:<port> <fingerprint>`:

```sh
screenreader-mcp pair 192.168.1.20:8765 sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs
```

The address may also be written as the endpoint itself,
`tls:192.168.1.20:8765`, and is checked exactly as a `tls:` endpoint in a
configuration file is.

`pair` connects and checks the key before it asks for anything, so a wrong
bridge is never told the password. It then asks for the password without
echoing it, proves it to the bridge, asks for a reader name (offering the
bridge's own, such as `nvda`), and writes the reader into your `readers.json`
and the password into `credentials.json` beside it, both readable only by you.
It asks before replacing a reader it did not write itself, such as the shipped
`nvda`. After that, an agent connects with `connect_reader("lab-nvda")` and never
sees the password. No MCP tool can pair, unpair or read a password.

A bridge already serving a session closes every other connection before TLS, so
`pair` cannot check anything against it: it says the bridge is most likely in
use, writes nothing, and succeeds once that session ends.

| Option | What it does |
|---|---|
| `--password-stdin` | Read the password from the first line of standard input instead of asking. A second line, if any, is the reader name, and a third answers a question about replacing a reader; input that ends answers with the default, and "no". |
| `--no-store` | Verify the password and write the reader, but store the password nowhere; `pair` prints the environment variable that must supply it. |

`screenreader-mcp unpair <name>` removes a reader from your `readers.json` and
its password from `credentials.json` together.

**Where the password comes from at connect time**, in this order:

1. the environment variable `SCREENREADER_MCP_CREDENTIAL_<NAME>`, the credential
   name upper-cased with every character outside `A-Z` and `0-9` turned into
   `_` — so `lab-nvda` is `SCREENREADER_MCP_CREDENTIAL_LAB_NVDA`. On a cloud or
   CI machine, put the password in the platform's secret settings under that
   name;
2. `credentials.json`, a JSON object from credential name to password. On macOS
   and Linux the server refuses to read it while anyone but you can read it,
   and says how to fix that (`chmod 600`).

`readers.json` holds nothing secret and can be committed and passed with
`--config`; that, with the password in the environment, is how an ephemeral
machine is set up. `pair --no-store` on your own machine produces such a file.

**The connection itself** is TLS 1.3 only. The server ignores the bridge's
certificate except for its public key, whose SHA-256 must equal the pin, and it
sends the password only after that check. The bridge then answers either
`authenticated` or a refusal, and only then does the session begin.

A listening endpoint belonging to no configured reader is never reported and
cannot be connected to. The reader set is known before the process starts;
nothing is invented at runtime.

## When something does not work

**A tool answers with a precondition instead of doing anything.** That is the
correct state before connecting, and it is not a fault. The message says whether
what is missing is the session (`notConnected`) or the feature
(`featureNotOffered`). Ask the agent to call `connect_reader`; if a session is
already live, that reader did not list the feature this tool needs, and no
reconnect will change it. `connect_reader`'s summary names, in words, what the
connected reader does not offer.

**The client shows no tools at all.** Most clients load MCP servers at startup
and ask you to approve them — restart the client and approve this one. Check the
path you registered actually exists.

**The client shows only a handful of tools.** It is holding a list from an older
build. Reconnect the server in your client.

**`list_readers` says nothing is listening.** The bridge is not started. In
NVDA: **NVDA+n → Tools → NVDA MCP Bridge…** and press **Start**. TLS endpoints
report `unknown` rather than `listening`, because liveness cannot be tested
without connecting.

**`connect_reader` on a TLS endpoint is refused.** The message names the cause
and the remedy:

| Cause | What to do |
|---|---|
| The key does not match the pin | The bridge's key changed (its `tls` folder was deleted) or this is not the bridge you paired. Run `pair` again only if you expected the change. |
| Wrong password | Correct the environment variable if it is set; otherwise run `pair` again. |
| Locked out | The bridge has blocked this machine after repeated wrong passwords, and the block does not expire. A person at the bridge must unblock the address in its Unblock addresses dialog; fix the stored password with `pair` first. |
| The bridge closed the connection at once | The bridge is most likely in use by another session, which it serves alone. It closes every other connection before TLS, so no password was sent. Try again when that session ends; the server does not try the reader's next endpoint. |
| No password | Neither the environment variable nor `credentials.json` holds the credential. Set the variable the message names, or run `pair`. |
| `credentials.json` readable by others | Run the `chmod 600` the message gives. |

The local endpoint fails the same way when another session holds the bridge:
the bridge closes the connection before answering `hello`, and the message says
it is most likely in use.

**`connect_reader` reports a protocol mismatch.** The bridge and the server
speak different wire protocol versions. Their own version numbers are unrelated
and need not match; the protocol version must. Each release's notes name the
protocol version it speaks: install the release of the other half that speaks
the same one.

**A call fails with an unmarshalling error about JSON and Go structs.** The
client is sending a schema this build no longer has, or omitting a parameter
this build added — it is holding a cached copy of the surface from before you
upgraded. Read `screenreader://tools` to see what the running build actually
takes, then reconnect the server in your client so it lists again. The quiet
version of this failure is worse and looks like nothing: a parameter the client
does not know about is simply never sent, and the server applies its default.

**Calls start failing after a quiet spell.** The bridge drops an idle session on
its own inactivity watchdog. `status` makes a real round trip to the reader when
a session is live, so it tells you what is true now rather than what was true
when you connected; `connect_reader` again to start fresh.

**You replaced the binary with a newer one.** stdio MCP gives every client its own process, so a
running client keeps the old one until it respawns it. The tool *names* it
cached are still right — the list is a constant — so this alone is not something
to repair. Reconnect only if this build changed the surface: a tool added or
removed, **or a tool's parameters or result changed**.

## Contributing

Building from source and developing the server are in
[CONTRIBUTING.md](../CONTRIBUTING.md).

## License and warranty

GPL version 2 or later; see [LICENSE](../LICENSE) and COPYING.txt. The server
comes with **no warranty of any kind**, to the extent the law allows; sections 11
and 12 of COPYING.txt say so in full. You use it at your own risk, including the
risk of a reader on another machine described above. To report a security
problem privately, see [SECURITY.md](../SECURITY.md).
