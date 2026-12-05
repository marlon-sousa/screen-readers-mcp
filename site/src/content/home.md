---
description: An MCP server that gives an AI agent a real screen reader: it presses keys, hears what the screen reader says, and asks the person at the computer when it is stuck.
---

# screen-readers-mcp

screen-readers-mcp gives an AI agent a real screen reader. The agent presses
keys, hears what the screen reader says, reads what it sends to a braille
display, and asks the person at that computer when it gets stuck. Today the one
supported screen reader is NVDA, on Windows, and more are planned: see
[Supported screen readers](#supported-screen-readers). To try it, go to
[Getting started](#getting-started).

**It gives the agent full control of the computer the screen reader runs on.**
Read [Safety](#safety) before you install it.

## Contents

<!-- contents -->

## What an MCP is

The Model Context Protocol, MCP, is the standard way an AI agent such as Claude
Code reaches a tool it was not built with. A separate program, called an MCP
server, tells the agent which tools it offers, and the agent calls them when it
needs them.

screen-readers-mcp is one of those servers. The tools it offers are a screen
reader: pressing its keys, listening to it, and asking it questions.

## What it offers

Checking whether something works with a screen reader has always meant a person
doing it: press the keys, listen to what is said, decide whether that is right.
Tools that inspect the accessibility tree cannot replace that, because the tree
is not what a user hears. A control can be exposed perfectly and still be
announced as nothing at all.

This project hands that same loop to an agent. It presses the keys and it
listens, on a real computer, with a real screen reader and whatever settings it
has there. Nothing is simulated.

That computer can be yours, a test machine, or a virtual machine, on the desk in
front of you or on the other side of the world. In this page it is called the
**screen reader's computer**, and whoever sits at it, if anyone does, the
**person at that computer**.

### Testing websites

The agent can read a whole page the way a user would arrow through it, move by
headings, links and form fields with single-letter navigation, fill in forms,
and listen for a live region to speak. It can also confirm that something was
**not** announced, which is often the bug.

### Testing applications

The agent can tab through a dialog and hear each control announced, check the
tab order, type text in any language and keyboard layout, and ask what a control
reports about itself when what it hears looks wrong.

### Developing screen reader add-ons

The agent can press an add-on's keys and hear what it says, make the screen
reader's log more detailed, wait for an error to appear in it, and change a
setting for the test, which is put back afterwards. When a test needs the screen
reader restarted, the agent waits for it to come back and carries on.

### Checking braille

What a screen reader sends to a braille display is often abbreviated differently
from what it speaks. The agent can read both and compare them.

### Reproducing bugs and catching regressions

The agent receives what the screen reader says as text, so repeating the same
steps gives the same words every time, and a change in what is announced shows
up as a plain difference rather than a matter of opinion. The agent can also
run several steps back to back, fast enough to interrupt the screen reader in
the middle of a sentence, and match each thing it said to what the screen
reader was doing at that moment, in its log.

### Testing from another computer

The agent does not have to run where the screen reader does. It can drive a
screen reader on another computer or a virtual machine over the network, such as
NVDA on Windows from a developer's Mac or Linux machine. That computer can sit
in another room with nobody at it.

### Working beside a blind person

The agent can work with a blind developer or tester at the computer: speak to
them, ask them a question and wait for the answer, and hand control back when a
task needs a person. They can interrupt it at any time, and stop everything
with one key.

## Why an agent, and not only end-to-end tests

An end-to-end test checks what its author thought to check. It is fast and
repeatable, and it is the right thing to run on every change. But it only finds
the problems someone already expected, and writing one for every way a screen
reader user can get stuck is a lot of work before anything has been fixed.

An agent brings what such a test cannot: judgement. It explores a page or an
application the way a screen reader user would, decides whether what it hears
makes sense, and notices what nobody wrote a check for: a button announced only
as "button", a dialog that opens without a word, an error shown on screen but
never spoken, focus that lands somewhere unexpected.

The agent also declares who it is standing in for, called its persona and
described under [Personas](#who-the-agent-stands-in-for-personas). That is what
makes its findings dependable. Standing in for an ordinary user, it may use
only what such a user would, so "I could not do it" means a real user could not
either. Acting as a validator, it works under the same limits and describes
each failure against the criterion it breaks, such as those of the Web Content
Accessibility Guidelines (WCAG), with what the screen reader actually said as
evidence.

That makes it a fast inspection tool for developers: point it at a page or a
feature, and get back a list of what needs fixing and why. Once those are
fixed, end-to-end tests keep them fixed, and the agent can help write them,
since it has just walked the same steps.

Two limits are worth knowing:

- **It covers what a screen reader user experiences.** Criteria a screen reader
  cannot observe, such as colour contrast or a visible focus indicator, need
  other tools.
- **It is an inspection, not a certification.** Its findings come with
  evidence, and a person should still review them.

## How it works

There are two programs.

The **server**, `screenreader-mcp`, is the MCP server. The agent's MCP client,
Claude Code or any other, starts it and talks to it. The server does not know
anything about any particular screen reader.

The **bridge** runs inside the screen reader, and each screen reader has its
own. It does the real work: it presses the keys, captures what the screen
reader says and brailles, and answers questions about it. Nothing listens until
someone at that computer starts it. NVDA's bridge is an add-on, NVDA MCP Bridge.

The two are separate on purpose. Restarting the screen reader is itself
something a test may need, and the server has to survive it.

The server never connects to a screen reader on its own: the agent asks it to.
From the moment the agent connects until it disconnects is a **session**, and
everything the agent does with a screen reader happens inside one.

Every tool is listed from the moment the server starts. Until a session has
started, the tools that need a screen reader refuse and say so. Once it has, a
tool works if that screen reader's bridge supports it.

## Supported screen readers

Today the one supported screen reader is **NVDA**, on Windows.

The server was built so that other screen readers can join without changing it:
each needs only a bridge of its own. Support for more screen readers is planned.
Each will appear in the table below when its bridge is ready, with what it
offers, which may not be everything NVDA does.

<!-- offered -->

## Getting started

You need NVDA 2026.1 or later on Windows, and an MCP client such as Claude
Code. In short: download the server and NVDA's bridge from
[Downloads](/downloads/), install the bridge in NVDA, start it, add the server
to your MCP client, and ask your agent to connect.

[Get started](/get-started/) walks through each step, and a first session.

## Connection modes

How the bridge listens is chosen at the screen reader's computer. Only one
agent can drive it at a time, in either mode.

### On the same computer

<!-- connection: local -->

For an agent on the same computer as the screen reader. It needs nothing set up,
and nothing on the network can reach it.

On NVDA this is the default: the bridge listens on a Windows named pipe that
only the account running NVDA can open.

### From another computer

<!-- connection: tls -->

For an agent on any other computer. The bridge listens on a network address and
port, and the connection is encrypted with TLS, the same protection secure
websites use. Before it can send anything, the agent's side must prove a
password.

Someone at the screen reader's computer chooses the address, the port and the
password. Whoever runs the agent then pairs their server with that bridge,
once, using the address, the port and the bridge's fingerprint: a short code
that proves the server is talking to the right bridge.

**Whoever has the password controls that computer.** On NVDA, the bridge warns
before it first listens on the network, announces every connection and every
failed attempt, and blocks an address after five wrong passwords until someone
at that computer unblocks it.

The [NVDA add-on](/nvda/#connection-modes) page describes NVDA's dialog for all
of this, and [the server](/server/#a-reader-on-another-machine) page describes
pairing.

## Who the agent stands in for: personas

When the agent connects, it must say who it is standing in for. That is its
**persona**, and it decides what a finding means, so it stays fixed for the
whole session.

### User

An ordinary screen reader user, who is not an expert. The agent uses only what
such a user would: moving with Tab and the arrow keys, activating things, and
the screen reader's ordinary reading commands. If a task cannot be done that
way, **the task has failed**. The agent does not work around it with tricks a
real user would not know.

### Validator

The same limits as a user, so that "it can be reached" means the same thing in
the agent's report as it would for a person, plus the tools to inspect and
describe what it finds. It may step outside a user's commands only to describe
a failure it has already found, never to get past one, and it says when it
does. This is the persona for an accessibility audit.

### Expert

Nothing is off limits. The screen reader's log, its settings and its internals
are what this persona is for, because it is working out how something behaves
rather than giving a verdict. This is the persona for developing and debugging
a screen reader add-on.

### The screen reader's own account

The server states the rule for each persona, and the bridge names the screen
reader's commands that fall on each side of it. On NVDA, the bridge reads those
commands out of NVDA while it runs, so if a key has been changed on that
computer, the agent is told the key that is really there.

## Hearing the agent work: silent or live

The agent also chooses, when it connects, whether the screen reader is heard at
its computer during the session.

- **Silent**: the agent hears everything and the screen reader makes no sound.
  Nothing is lost, and nothing waits for audio to finish, so this is what
  almost every session wants.
- **Live**: the screen reader speaks normally and the agent hears it too. It is
  for when someone wants to listen along, or when how something sounds is what
  is being tested.

Some of what a screen reader says is a sound rather than words, such as NVDA's
tone for focus mode. A silent session asks the screen reader to say those in
words instead, so the agent does not miss them. A live session leaves the
sounds as they are.

A silent session leaves the person at that computer unable to hear their own
screen reader, so there is a limit on it, set at that computer, which no agent
can change. If nothing has been said to them for a while they are warned, and if
it goes on, their speech comes back while the agent carries on working. On
NVDA, the warning comes after 45 seconds and speech returns after 90, unless
someone at that computer has changed them.
[At the screen reader's computer](#at-the-screen-readers-computer) says more.

## Tools

These are the tools the agent sees. Each says what it lets the agent do and
which screen readers support it. How an agent calls them is in the
[tool reference for agents](/tools/), which the server also tells the agent
itself.

### Connecting

#### Listing screen readers

<!-- tool: list_readers -->

Which screen readers the server knows, and whether each one's bridge is
listening.

#### Connecting to a screen reader

<!-- tool: connect_reader -->

Starts a session with one screen reader, as a persona, silent or live. The agent
is told the screen reader's version, its language, the keyboard layout, what it
can do, and whether anybody is at that computer.

#### Disconnecting

<!-- tool: disconnect_reader -->

Ends the session. The screen reader gets everything back the way it was,
including its speech.

#### Checking the connection

<!-- tool: status -->

Whether the session is still alive, checked with the screen reader there and
then.

### Acting

#### Pressing keys

<!-- tool: press_gesture -->

Presses keys exactly as a user would, the screen reader's own commands included,
and hears what was said in response. The application cannot tell it from a real
key press.

#### Typing text

<!-- tool: type_text -->

Types text into whatever has focus, accented letters and punctuation included,
whatever the keyboard layout.

#### Running several steps at once

<!-- tool: run_sequence -->

Presses, types and waits several times in a row, faster than separate requests
could, for timing a person could not manage by hand.

#### Choosing a mode

<!-- tool: set_state -->

Puts the screen reader into a mode on purpose, such as NVDA's browse mode or
focus mode, instead of pressing the key that toggles between them and guessing
where it lands.

### Listening

#### Reading what was said

<!-- tool: get_speech -->

Everything the screen reader has said since a point the agent chooses.

#### Reading the last thing said

<!-- tool: get_last_speech -->

Just the most recent thing the screen reader said.

#### Marking a point in the speech

<!-- tool: get_next_speech_index -->

Marks "now", so the agent can later read everything said after it, such as what
an application announced on its own.

#### Waiting for a phrase

<!-- tool: wait_for_speech -->

Waits until the screen reader says something containing a given phrase. Not
hearing it is an answer too: that is how the agent shows something was not
announced.

#### Waiting for the screen reader to finish

<!-- tool: wait_for_speech_to_finish -->

Waits until the screen reader has stopped talking, for example after it reads a
whole document aloud.

#### Reading the braille display

<!-- tool: get_braille -->

What the screen reader sent to the braille display.

### Reading a whole page

#### Reading the page

<!-- tool: get_document_snapshot -->

The whole web page or document the screen reader is showing, line by line, the
way a user would arrow through it: headings with their levels, links, and form
fields with their state, in the screen reader's own words.

### Asking the screen reader about itself

#### What has focus

<!-- tool: get_focus_info -->

The focused control's name, role, states and value, and the application it
belongs to.

#### Which mode it is in

<!-- tool: get_state -->

The screen reader's modes. On NVDA: browse or focus mode, speech mode, sleep
mode and input help.

#### Reading a setting

<!-- tool: get_config -->

One of the screen reader's settings.

#### Changing a setting

<!-- tool: set_config -->

Changes one of the screen reader's settings for the session. It is never saved,
and everything the session changed is put back when it ends.

### Following the screen reader's log

#### Marking the log

<!-- tool: get_log_position -->

Marks the log at this moment, with the time, so the agent can later read what
happened from there.

#### Reading the log

<!-- tool: get_log -->

Part of the screen reader's log: since a mark, over the last few seconds, or
while a given command ran.

#### Waiting for the log

<!-- tool: wait_for_log -->

Waits until something matching appears in the log, which is how the agent
catches an error that only happens sometimes.

#### Making the log more detailed

<!-- tool: set_log_level -->

Makes the log more detailed for the rest of the session. It cannot recover what
was not logged before, so the agent raises the level first and then repeats what
it is investigating.

### Talking to the person at the computer

In a silent session the person at the screen reader's computer cannot hear their
screen reader, and may not be able to see the agent's chat at all, so these are
how the agent reaches them.

#### Speaking to the person

<!-- tool: announce -->

Says a message out loud at that computer, even in a silent session. The person
cannot reply to it.

#### Asking the person something

<!-- tool: ask_user -->

Asks a question, or asks the person to do something, and gives them their
speech back while they do it.

#### Waiting for the answer

<!-- tool: wait_for_user_reply -->

Waits for the answer to that question: an acknowledgement, or the words the
person wrote.

#### Reading what the person wrote first

<!-- tool: listen_to_user -->

Reads a message the person wrote to the agent without being asked. Until it has
read it, the agent cannot do anything else with the screen reader.

## At the screen reader's computer

This is what the person at the screen reader's computer can do. The person
running the agent may be the same person, or somebody else, or there may be
nobody there at all.

### Starting the bridge

Nothing listens until someone at that computer starts the bridge, and the
bridge can also be set to start by itself whenever the screen reader does.

On NVDA, open the NVDA menu with **NVDA+n**, then **Tools**, then **NVDA MCP
Bridge…**, and press **Start**. The same dialog chooses the connection mode,
shows what the bridge is doing, and has the checkbox to **start automatically
when NVDA loads**. NVDA says so each time the bridge starts that way, and on the
network it first asks for confirmation that the risk is accepted.

### Unattended computers

A computer nobody is sitting at, such as a test machine in another room, can be
marked **unattended**. That turns off the limit on silent sessions, which only
exists to protect a person who cannot hear, and it tells the agent that nobody
is there, so it does not spend time talking to an empty room. Every computer
starts out marked as attended.

On NVDA, it is a checkbox in the bridge's dialog.

### Writing to the agent

The person at the computer does not have to wait to be asked. They can write to
the agent at any moment: to stop it, to point something out, or to ask for a
minute. While they write, the agent can do nothing on that computer, and they
hear everything, even in a silent session.

On NVDA, **NVDA+control+shift+a** and then **M** opens the dialog to write in.
Ready-made replies such as "Yes", "No" and "Stop what you're doing" are one key
away there, and can be changed. When the agent has asked something,
**NVDA+control+shift+a** and then **A** answers "I did it" without opening
anything.

### The panic key

There is always one key that stops everything: it stops the bridge, ends the
session and gives speech back, whatever the agent, the server or the connection
is doing.

On NVDA, it is **NVDA+control+shift+a** and then **P**.

The [NVDA add-on](/nvda/) page describes every control of NVDA's dialogs, the
other keys after NVDA+control+shift+a, and where the settings are kept.

## Safety

**This gives an AI agent full control of the computer the screen reader runs
on.** Through the bridge, the agent can press any key and type anything, as the
person logged in there: open programs, read, change or delete their files, send
messages, install software. It does whatever it is instructed to do, by whoever
runs it or by anything it reads that manages to instruct it, such as a web page,
a document or an email. Use it only with an agent and instructions you trust,
watch what it does, and stop the bridge when it is not in use.

The other danger is a screen reader that goes silent on a blind person and
stays silent. Every bridge is held to these rules, which prevent it:

- **Nothing listens until someone at that computer starts the bridge**, and a
  listening bridge changes nothing until a session starts, so it is safe to
  leave installed.
- **Speech comes back however a session ends**: the agent disconnecting, an
  error, a lost connection, the screen reader shutting down, or the panic key.
- **A silence has a limit, set at that computer**, and no agent can change it.
- **The agent is told whether anybody is at that computer**, so it can keep
  them informed.

On NVDA, the person at that computer also allows each session: unless they turn
it off, the bridge asks before every session starts, saying where the agent is
and whether the session is silent, and changes nothing until they answer. And the
synthesizer NVDA was set up with stays loaded the whole time. A silent session
holds speech back before it reaches the synthesizer, so getting speech back never
depends on reloading anything.

This is a development tool. It is not designed for secure screens, such as the
Windows sign-in screen, and should not be relied on there. To report a security
problem, see [Security](/security/).
