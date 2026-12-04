---
order: 7
description: What the bridge lets an agent do to your computer, what keeps a blind person from being left without speech, and what is and is not protected.
---

# What the bridge can do to your computer

## Full control, as you

**This gives an AI agent full control of your computer.** Through the bridge,
the agent can press any key and type anything, as you: open programs, read,
change or delete your files, send messages, install software.

It does whatever it is instructed to do: by you, or by anything it reads that
manages to instruct it, such as a web page, a document or an email. An agent
testing a web page reads that page, and a page can be written to give the agent
instructions.

So:

- use it only with an agent and instructions you trust;
- watch what it does;
- stop the bridge when you are not using it.

Each time the bridge starts by itself, NVDA says so, and reminds you that an
agent connected to it can take full control of the computer.

## Nobody is left without speech

The failure that matters most here is a screen reader that has gone silent on a
blind person. The add-on is held to four rules that prevent it:

1. **Nothing listens until the person at the computer starts it**, and a
   listening bridge changes nothing until a session connects, so it is safe to
   leave installed.
2. **Speech comes back on every way a session can end**: the agent
   disconnecting, an error, a timeout, a lost connection, NVDA shutting down,
   and the panic key, **NVDA+control+shift+a** then **P**.
3. **A silence has a ceiling, set at the reader's computer.** The person is
   warned when nothing has been said to them for a while, and gets their speech
   back if it goes on. No tool can change that limit. See
   [the silence cap](/guide/capture/#the-silence-cap).
4. **The agent is told whether anybody is there**, so a well-behaved one
   narrates before long stretches of work on an attended computer.

The add-on never swaps your synthesizer, so there is nothing to reload when
speech comes back.

## On the network

In TLS mode, whoever has the password can do everything above from another
computer. The bridge says so before it first listens and starts only when you
continue; it announces every connection and every failed attempt; it blocks an
address after five wrong passwords; and it announces each time it starts on the
network by itself.

None of that makes a weak or shared password safe. Treat it as you would the
password to your Windows account, give it only to people you trust, prefer a
private network such as Tailscale or WireGuard to an open port, and stop the
bridge when you are not testing. On the computer running the server, the
password is stored in a file readable only by you, and in any backup of it.

## Not for secure screens

This is a development tool. It injects keystrokes and reads back what the reader
says, and it is not designed for, and should not be relied on in, secure
screens such as the Windows sign-in screen.

## Reporting a problem

To report a security problem privately, see [Security](/security/). This
software comes with no warranty of any kind, to the extent the law allows.
