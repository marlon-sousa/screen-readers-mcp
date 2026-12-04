---
order: 2
description: Whether you hear NVDA while the agent works, what the agent hears either way, and the limit on how long it may keep you from hearing.
---

# Silent and live capture

The capture mode decides one thing: **whether the person at the computer hears
the screen reader** during a session. The agent hears everything in both.

## Silent

NVDA's speech is captured and suppressed. You hear nothing from NVDA; the agent
reads every word. Capture is deterministic and fast, because there is no audio to
wait for. This is what an automated run wants, and it is the right choice for
almost every session.

Silent mode loses no speech. The add-on copies each utterance before suppressing
it, so the agent reads exactly what would have been spoken, and each utterance
carries the position in NVDA's log at which it was captured.

Your synthesizer is never swapped. It stays loaded and configured the whole
time, which is why ending a session gives your speech back at once, with nothing
to reload that could fail.

## Live

NVDA speaks normally, and the add-on captures what it says as it goes. Choose it
when a person needs to hear the run as it happens, or when how something
**sounds** is itself what is being tested.

A live session is paced by audio: anything NVDA reads aloud takes as long to
produce as it takes to say. A timeout tuned for one mode may be badly wrong in
the other.

## Sounds that carry meaning

Some of what NVDA tells you is a sound rather than words, such as the tone it
plays when you land in focus mode. Captured speech cannot contain a tone. The
`normalize` option of `connect_reader` asks the reader to turn those signals into
words for the session, where it offers the same information both ways.

The default is right in each mode, and most agents should leave it alone: a
silent session normalizes, because you hear nothing anyway; a live session does
not, because you would hear words in place of the sound you chose. What was
changed comes back in the answer, and is put back when the session ends.

## The silence cap

A silent session leaves you unable to hear your own screen reader. That is its
purpose, and it is also the one thing that could strand you: an agent that stops
reasoning, a client that hangs, a network that drops in the middle of a long
step. The silence cap bounds it, from the add-on's side, without the agent's
cooperation.

While a silent session runs, the add-on watches how long it has been since
anything was said **to you**. What the agent captures does not count; only what
reaches your ears does, so an agent that keeps you informed with `announce`
resets the clock by doing its job.

1. **The warning**, after 45 seconds by default: nothing has been said to you
   for a while, and the session is still running.
2. **Speech restored**, after 90 seconds by default: suppression ends and NVDA
   talks to you again. The session goes on, and the agent still captures
   everything.
3. **Suppressed again**, if a restored session goes quiet: the cap starts over,
   so it protects you more than once in a session.

Both times are set in the bridge dialog, and **no tool in the server can change
them**: an agent that could raise its own ceiling would not have one.

For a test computer nobody sits at, tick **This machine is unattended** in the
same dialog. That turns the cap off, and tells every agent that connects that
nobody is there, so it does not spend time talking to an empty room. The
default is attended, because a cap on an empty computer wastes a little speech,
and a missing cap on an occupied one strands a person.
