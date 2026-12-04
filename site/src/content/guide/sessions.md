---
order: 1
description: What an agent declares when it connects — the reader, the capture mode and the persona — and why each is fixed for the session.
---

# Sessions, readers and personas

Everything an agent does with a screen reader happens inside a **session**. The
server never connects on its own: the agent asks it to, and the session lasts
until the agent disconnects, the connection is lost, or the person at the
computer ends it.

## Finding a reader

`list_readers` names the readers this server knows, the endpoints it will try
for each, in order, and whether something is listening there. NVDA is known
from the start, on the named pipe the add-on listens on, so on one computer
there is nothing to configure. A reader on another computer is added by
pairing, described in [A reader on another machine](/guide/remote/).

## Connecting

`connect_reader` takes three things, and all three are required:

1. **The reader**, by name: `nvda`, or the name you gave a paired reader.
2. **The capture mode**, `silent` or `live`: whether the person at the computer
   hears the reader while the agent works. [Silent and live capture](/guide/capture/)
   explains the choice.
3. **The persona**: who the agent is standing in for.

The answer opens with one sentence describing what the agent reached: the reader
and its version, the operating system, the reader's language, the keyboard
layout, and what this reader does not offer. Then come the features the reader
listed, the stance the persona puts the agent under, and whether anybody is
expected at that computer.

The capture mode, the persona and the reader's log level are **fixed for the
session**. Changing one means disconnecting and connecting again, because a
finding means something only under the conditions it was found in.

## Personas

| Persona | What it stands in for |
| --- | --- |
| `user` | An ordinary screen reader user, not an expert. The agent uses what the platform's accessibility contract assumes of such a user, plus the reader's ordinary reading commands. If a task needs anything that reaches past focus, such as object navigation, a review cursor or a simulated click, **the task has failed**; the agent does not work around it. |
| `validator` | The same keys and the same limits, so that "reachable" means the same in the agent's report as for a user, plus the reader's introspection to describe what it finds. It may step outside the ordinary keys only to describe a failure it has already found, never to get past one, and it says so when it does. |
| `expert` | Nothing is off limits: the reader's log, its configuration and its internals are what it came for, because it is finding out how something behaves rather than returning a verdict. |

The server states the rule; the reader states which of its own commands fall
inside it. NVDA reads its key bindings out of itself while it runs, so a key you
have rebound is described as it actually is on your computer. An agent reads
that list from the `screenreader://reader-guidance` resource once it is
connected.

## Features

Every tool is listed from the moment the server starts, whether or not a reader
is connected. Four of them work with no session: `list_readers`,
`connect_reader`, `disconnect_reader` and `status`. Every other tool needs a
**feature**, a dotted name such as `input.keys` or `query.braille`, and works
only once a connected reader has listed it. The NVDA add-on lists all sixteen.

A tool called without its feature answers with an error naming what is missing,
`notConnected` or `featureNotOffered`, and sends nothing to the reader. The
[tool reference](/tools/) names the feature each tool needs.

## Ending a session

`disconnect_reader` ends it, and the reader puts back everything it changed:
speech, settings, log level. The same happens on every other way a session can
end — an error, a lost connection, NVDA shutting down, the bridge's inactivity
watchdog, and the person's own panic key.

One session at a time: while a session runs, the add-on hangs up on any other
connection at once, and that caller is told the bridge is most likely in use.
