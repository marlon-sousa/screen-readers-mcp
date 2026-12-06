---
description: Install the server and the NVDA add-on, start the bridge, register the server with your MCP client, and run a first session.
---

# Get started

screen-readers-mcp has two halves, and you need both:

1. **`screenreader-mcp`**, the server: one program, which your MCP client
   (Claude Code, or any other) launches and talks to.
2. **NVDA MCP Bridge**, an NVDA add-on, which does the work inside NVDA.

You need NVDA 2026.1 or later, on Windows.

> **Before you start: this gives an AI agent full control of your computer.**
> Through the bridge, the agent can press any key and type anything, as you. It
> does whatever it is instructed to do, by you or by anything it reads that
> manages to instruct it, such as a web page or an email. Use it only with an
> agent and instructions you trust, watch what it does, and stop the bridge when
> you are not using it. [Safety](/#safety) says more.

## 1. Download both halves

From [Downloads](/downloads/), get:

- the server, for your system. Extract it into a folder of your choice: it holds
  one program, `screenreader-mcp.exe` on Windows, with no runtime to install;
- the add-on, `nvdaMcpBridge-<version>.nvda-addon`.

The two have their own version numbers, which do not need to match. What has to
match is the **wire protocol version**, which every release names.

On macOS or Linux, the server drives NVDA on another computer, as
[Connection modes](/#connection-modes) describes.

## 2. Install the add-on

Open the `.nvda-addon` file with NVDA, confirm the installation, and restart
NVDA when it asks.

## 3. Start the bridge

Nothing listens until you say so. Open the NVDA menu with **NVDA+n**, then
**Tools**, then **NVDA MCP Bridge…**, and press **Start**. NVDA says "Bridge
started".

The same dialog has a checkbox, **Start bridge automatically when NVDA loads**,
if you would rather not do this after every restart. Each time the bridge starts
that way, NVDA tells you.

The bridge listens on a named pipe that only your own Windows account can open,
so nothing on the network can reach it. To let an agent on another computer
drive NVDA, see [Connection modes](/#connection-modes).

## 4. Register the server with your MCP client

For Claude Code, in a terminal:

```sh
claude mcp add --scope user screenreader -- C:\path\to\screenreader-mcp.exe
```

Any other MCP client works the same way: it launches the program and talks to it
over standard input and output. The server needs no arguments, because it ships
knowing where the add-on listens.

Restart the client if it asks, and approve the server when it asks you to.

## 5. A first session

Ask your agent something like:

> List the screen readers you can reach, connect to NVDA in silent mode as a
> user, and tell me what NVDA says when you press NVDA+t.

The agent will:

1. call `list_readers`, which says NVDA is listening;
2. call `connect_reader` with the reader, a capture mode and a persona. NVDA
   asks you whether to allow the session: two high beeps sound and a dialog
   opens with focus on the question. Press Tab to reach **Allow** and press
   Enter, or press Alt+A. While the session is
   silent you cannot hear NVDA; the agent hears it instead;
3. press `sr+t` with `press_gesture`, and read back what NVDA said, which is the
   title of the window in front;
4. call `disconnect_reader`, and NVDA speaks to you again.

If anything goes wrong while you cannot hear NVDA, press **NVDA+control+shift+a**
and then **P**. That is the panic key: it stops the bridge, ends the session and
gives your speech back, whatever the agent is doing.

## Where to go next

- [Personas](/#who-the-agent-stands-in-for-personas): who the agent stands in
  for, and what that means for what it finds.
- [Silent or live](/#hearing-the-agent-work-silent-or-live): whether you hear
  NVDA during a session, and the limit on how long you may be kept from hearing
  it.
- [Tools](/#tools): everything the agent can do.
