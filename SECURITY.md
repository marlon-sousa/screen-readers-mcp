# Security

## Reporting a vulnerability

Please report security problems privately, not in a public issue. On GitHub,
open this repository's **Security** tab and choose **Report a vulnerability**.
Only the maintainer sees the report, and the conversation about it stays
private until a fix is released.

A useful report says which component is affected (the server, the NVDA add-on
or the VoiceOver bridge), which version, what an attacker needs (a network
route, the password, a program running on the same computer), and how to
reproduce it.

There is no fixed deadline for an answer or a fix, but a problem that lets
someone control a computer without the password comes before any other work.

## Supported versions

Only the latest release of each component receives security fixes. The project
is in its first releases, so the answer to "is my version affected?" is
usually "upgrade and check again".

## What is in scope

Most of all, anything that weakens the network mode of a bridge, where another
computer can drive the one running the screen reader:

- connecting, or sending any command, without the password;
- learning the password, or a hash of it, from the network;
- getting past the key pin the server checks, or past an address block;
- a bridge listening on the network when nobody at that computer chose it.

Also in scope: a way for the agent, through the server's tools, to reach a
password, a key, or a setting no tool is meant to touch, and anything that
leaves a blind person's screen reader silent after a session ends.

## What is not a vulnerability

- Someone who has the password controlling the computer. That is what the
  network mode does, and the bridge warns about it before it first listens.
- Programs running as the same user reading the server's `credentials.json` or
  the bridge's settings. Both are protected by the operating system's file
  permissions, as the documentation says.
- Guessing a weak password from many addresses. Each address is blocked after
  five wrong passwords, and a strong password is the remaining defence.

This software comes with no warranty; see [LICENSE](LICENSE) and COPYING.txt.
