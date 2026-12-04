---
order: 6
description: Letting an agent on another computer drive NVDA — turning on TLS at the reader's computer, and pairing at the agent's.
---

# A reader on another machine

By default the bridge listens on a named pipe that only your own account on the
same computer can open. To let an agent on another computer drive NVDA, the
bridge listens on the network with **TLS** instead, and the server proves a
password before it can send a single command.

> **Whoever has the password controls the computer running NVDA.** A session can
> press any key and type anything there, as the person logged in, and hear what
> NVDA says. Read [What the bridge can do to your computer](/guide/safety/)
> before turning this on.

## At the computer running NVDA

Only a person at that computer can turn the network on.

1. Open the bridge dialog: NVDA menu, **Tools**, **NVDA MCP Bridge…**.
2. Stop the bridge if it is running, and set **Connection mode** to **TLS**.
3. Fill in the **Address**, an IP address of this computer or `0.0.0.0` for
   every network interface, and the **Port**, from 1024 to 65535.
4. Press **Set password…** and type the password twice. Only a one-way hash of
   it is stored.
5. Press **Start**. The first time, a warning says what TLS grants, and nothing
   listens until you press **Continue**; **Cancel** is the default button. Tick
   **Don't show this again** to stop it appearing before every start.

The dialog then shows the **Key fingerprint**, which begins `sha256=`, and
**Copy fingerprint** puts it on the clipboard. Give the address, the port and
the fingerprint to whoever runs the server. None of them is secret. The password
is, and goes separately.

The first time NVDA listens on the network, Windows asks whether to allow
`nvda.exe` through the firewall. Answering needs administrator rights.

## At the computer running the server

Pair once, in a terminal:

```sh
screenreader-mcp pair 192.168.1.20:8765 sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs
```

`pair` connects and checks the bridge's key before it asks for anything, so a
wrong bridge is never told the password. It then asks for the password without
showing it, proves it to the bridge, asks for a name for the reader, and stores
the reader and the password in your own configuration, readable only by you.

From then on an agent connects with `connect_reader` and that name, and never
sees the password. No tool in the server can pair, unpair or read a password.
`screenreader-mcp unpair <name>` removes the reader again.

On a cloud or CI machine, the password can come from an environment variable
instead; the [server page](/server/#a-reader-on-another-machine) says how, and
what each refusal means.

## While it listens

- NVDA says "Remote connection from" and the address when a session from
  another computer starts, and "Remote connection ended" when it ends.
- NVDA tells you about a wrong password, and about a connection from a blocked
  address.
- Five wrong passwords in a row from one address block it. A block never ends by
  itself; **Unblock addresses…** in the bridge dialog lifts it.
- One session at a time: any other connection is refused before its password.
- If the network drops, the session ends and your speech comes back.

## Starting automatically on the network

Ticking **Start bridge automatically when NVDA loads** while TLS is selected
shows the same warning, and **Continue** keeps the box ticked. From then on,
each time NVDA starts, it says the bridge is listening on the network and that
an agent connected to it can take full control of the computer. If the warning
was never accepted, the bridge stays stopped when NVDA starts, and says so.

## Keeping it safe

Stop the bridge when you are not testing, and keep it off the open internet. To
reach a computer far away, a private network such as Tailscale or WireGuard is
the recommended route. If you forward a router port instead, limit it to the
addresses you expect at the router or firewall: the add-on does not filter by
address.
