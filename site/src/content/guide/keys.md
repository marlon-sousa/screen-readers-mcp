---
order: 4
description: How an agent writes the keys it presses, how it types text, and how it runs several steps in one call.
---

# Pressing keys and typing

## Writing a key

Keys are written the way the platform's own documentation writes them:
`windows+d`, `control+home`, `alt+tab`, `downArrow`. The screen reader's own key
is `sr`, on every reader; on NVDA, `nvda` is accepted too.

- `+` joins keys pressed together, modifiers first: `sr+control+f`.
- A list is a sequence, pressed one after the other. A layered command is two
  entries: `["sr+control+shift+a", "m"]`.
- A single character is the key that types it on the computer's keyboard
  layout, and the `+` key itself is `plus`.
- Case does not matter.

**The whole list is checked before anything is pressed.** A name the platform
does not have is refused, with the names it would accept, and nothing is
pressed. The `screenreader://key-notation` resource lists every name; which key
does what on this NVDA is in `screenreader://reader-guidance`, read out of the
running reader.

A key is a press and a release, so a modifier cannot be held across several
keys. Holding alt while pressing tab several times cannot be written: sent
twice, `alt+tab` returns to where it started. On Windows, the ways to reach a
window that survive this are naming the application (the Start menu, typing its
name, Enter) and a switcher that stays open when the keys are released, such as
`control+alt+tab`.

## Typing text

`type_text` types literal text into whatever has focus: a web address, a search,
a form field. It types characters rather than keys, so accented letters and
punctuation land correctly whatever the keyboard layout. It does not press
Enter or submit anything; the agent presses Enter as a key afterwards.

## Several steps in one call

`run_sequence` sends up to 32 steps in one call, lasting up to about 30 seconds,
and answers with all the speech they caused and a bookmark for each step. The
steps can be:

| Step | What it does |
| --- | --- |
| `press_gesture` | Presses one key or one combination. |
| `type_text` | Types text. |
| `delay` | Waits a fixed time, for an application's known timing. |
| `settle` | Waits until the reader stops talking. |
| `wait_for_speech` | Waits until an utterance contains a given text, then carries on. |
| `read` | Reports where focus landed, and optionally the braille display. |

The steps reach NVDA a fraction of a millisecond apart, so timing that is
impossible across separate calls, such as interrupting a command while it runs,
can be written here. The whole plan is checked against what the reader offers
before the first key, and it stops at the first failure. Nothing is undone: a
key cannot be un-pressed.

A sequence cannot react to what it hears, only stop. When what to do next
depends on what was said, that is two calls.

## Telling the person first

`press_gesture`, `type_text` and `run_sequence` take an `announce` text, which
NVDA speaks to the person at the computer before anything is pressed, even in a
silent session. In a silent session with someone there, that is the only thing
they hear, and it is how they know why keys are being pressed on their computer.
