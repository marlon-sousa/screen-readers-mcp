---
order: 3
description: How an agent reads what the reader said — the speech that comes back with each key, waiting for slow effects, braille, the whole document, and NVDA's log.
---

# Reading what the reader says

The agent works the way a screen reader user does: it presses something and
listens. This page is about the listening.

## Every key comes back with its speech

`press_gesture` and `type_text` return what the reader said, in the same answer.
After each key the reader waits a short grace window, 100 milliseconds by
default and set with `grace_ms`, and hands back the speech that arrived. So
pressing a key and hearing the result is one call, not three.

In a list of keys, each entry carries its own range of speech, so the agent can
see which key spoke and which said nothing.

**An empty answer means nothing had arrived yet, not that nothing happened.** A
window opening or a page loading takes longer than the grace window. The agent
reads again from where the answer ended, or waits for a phrase it expects. It
never presses the key again because the first answer looked quiet: that presses
it twice.

## Speech as a stream

Every utterance has an index, so speech is a stream the agent can bookmark and
read from:

| Tool | What it is for |
| --- | --- |
| `get_speech` | Everything said since an index, with the index to pass next time. |
| `get_last_speech` | Only the most recent utterance. |
| `get_next_speech_index` | A bookmark for now, for when something other than the agent is about to speak. |
| `wait_for_speech` | Waits until an utterance contains a given text. Not finding it is an answer, which is how an agent checks something was **not** said. |
| `wait_for_speech_to_finish` | Waits until the reader stops talking, for a long announcement or a document read aloud. Not a step to take after every key. |

## Braille

`get_braille` returns what NVDA sent to the braille display, on indices of its
own. Braille is often abbreviated differently from speech, which is exactly why
checking both is worth it.

## The whole document at once

`get_document_snapshot` returns the document NVDA is showing as the lines you
would arrow through: headings with their level, links, radio buttons with their
state, in NVDA's own words. It is NVDA's browse-mode text, not a walk of the
accessibility tree, so it is evidence about the screen reader rather than about
the web engine underneath.

It is a still frame. Anything the page does afterwards, such as a live region
updating or content still loading, is not in it. When focus is not in a
document at all, in a dialog or on the desktop, the answer says so.

## Asking the reader directly

`get_focus_info` describes the focused object, `get_state` reports the modes you
cannot hear (browse or focus mode, speech mode, sleep mode, input help), and
`get_config` reads a setting. These are for checking a result and for the
signals NVDA gives as a sound, not for finding out where the agent is: a user
finds that out by pressing a key and listening, and so does a good agent.

`set_state` puts NVDA **into** browse or focus mode rather than toggling it,
because the page may already have changed the mode, and a wrong guess sends
every key after it somewhere else. `set_config` changes a setting on your
running NVDA; an agent reads it first and puts it back.

## NVDA's own log

An agent can mark NVDA's log and read forward from the mark, read the last few
seconds of it, or wait until a matching record appears, which is how an
intermittent fault is caught. `set_log_level` raises NVDA's logging for the rest
of the session.

A log level cannot be raised after the fact: what was not logged was never
recorded. The agent raises the level, repeats what it is investigating, then
reads. Each utterance carries the log position it was captured at, so the agent
can go from "it said the wrong thing" straight to what NVDA was doing then.

Each session also leaves two files in the `nvdaMcpBridge` folder of your NVDA
user configuration: the bridge's own transcript, and NVDA's log for that
session.
