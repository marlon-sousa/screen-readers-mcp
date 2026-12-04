# 0061 — One key notation for every reader

Status: **proposed in conversation, 2026-12-04; not yet agreed.** Board entry
**11.41**. It goes together with [spec 0060](0060-a-bridge-lists-its-features.md)
(board entry **11.40**), in one PR, for the reason 0060 gives: both change the
contract before the freeze, and every half changes at once.

The one-line summary:

> **Keys are written the way the platform's own documentation writes them —
> `windows+d` on Windows, `command+q` on a Mac — plus one token, `sr`, for the
> screen reader's own key; and `hello` says which platform the reader runs on,
> because using a screen reader as its user means knowing the operating system
> under it.**

---

## Part 1 — why

### 1.1 Today the notation belongs to each reader

§5 of `protocol.md` says a gesture id is "the reader's own user-facing command
notation", passed through and never interpreted by the server. So an agent
writes `NVDA+f7` for one reader and `vo+f7` for the other, a third reader would
bring a third notation, and nothing in the contract says what any token means.

The pieces of a shared notation already exist, built one entry at a time:

- **Key names**: the VoiceOver bridge spells keys as NVDA does (`pageUp`,
  `leftArrow`) since board entry 13.19.
- **Several keys at once**: `leftArrow+rightArrow` on VoiceOver since 13.22.
- **The reader's key, resolved from the machine**: `NVDA` on NVDA, `vo` on
  VoiceOver since 13.25.
- **A source prefix**, `kb:`, which existed to tell keys from VoiceOver's
  command names; those names were deleted in 13.31.

What is missing is the decision of who owns which token.

### 1.2 Keys belong to the platform; one key belongs to the reader

Decided in the conversation that produced this spec:

- **The Windows key is the Windows key under NVDA and under JAWS alike.** A key
  name means a physical key on a platform, whatever screen reader runs there.
- **The names are the ones the platform's documentation uses.** Windows
  documentation says Windows+D shows the desktop; Mac documentation says
  Command+Q quits. An agent learns shortcuts from that documentation, and making
  it translate them into neutral names first is one more place to get them
  wrong. So `super`, proposed and rejected, is not in the notation.
- **Only one token belongs to the reader: `sr`**, the screen reader's own key —
  the NVDA key, the VO keys, JAWS's Insert, TalkBack's modifier.

### 1.3 The agent must know the platform

Using a screen reader as its user means knowing the operating system under it:
its shortcuts, its dialogs, how its applications behave. JAWS and NVDA both run
on Windows, so the reader's name does not say which platform it is, and `hello`
carries only the reader's `name` and `version` today.

---

## Part 2 — the notation

### 2.1 Grammar

- **A gesture id is tokens joined by `+`, pressed together**: every modifier
  held, then the remaining keys pressed together, then all released in reverse.
  `control+pageUp`, `sr+f7`, `leftArrow+rightArrow`.
- **`pressGesture`'s list is a sequence.** A layered command is two entries:
  `["sr+control+shift+a", "m"]`.
- **Case does not matter.** No spaces.
- **The `+` key is written `plus`**, since `+` separates tokens.
- **A single character names the key that produces it on the active layout**,
  with Shift added when the layout needs it. That is already what both bridges
  do: NVDA's `KeyboardInputGesture.fromName` asks `VkKeyScanEx`
  (`keyboardHandler.py`, NVDA 2026.1), and the VoiceOver bridge asks
  `UCKeyTranslate` (board entry 13.17).
- **There is no source prefix.** Every id is keys; touch, when it comes, is its
  own command (spec 0060, 2.1).

### 2.2 The tables

The contract publishes one table per platform. A name is accepted on a platform
only if its table lists it; synonyms are listed, never guessed.

**Modifiers**

| Key | Windows | macOS |
|---|---|---|
| Control | `control`, `ctrl` | `control`, `ctrl` |
| Alt / Option | `alt` | `option`, `alt` |
| Shift | `shift` | `shift` |
| Windows / Command | `windows`, `win` | `command`, `cmd` |
| Fn | — | `fn` |
| The screen reader's key | `sr` | `sr` |

**Keys both platforms name the same way**: `space`, `tab`, `escape` (`esc`),
`leftArrow` (`left`), `rightArrow` (`right`), `upArrow` (`up`), `downArrow`
(`down`), `home`, `end`, `pageUp`, `pageDown`, `f1` to `f20`, `capsLock`, the
numeric keypad (`numpad0` to `numpad9`, `numpadPlus`, `numpadMinus`,
`numpadMultiply`, `numpadDivide`, `numpadDecimal`, `numpadEnter`), and every
character.

**Keys each platform names its own way**

| Key | Windows | macOS |
|---|---|---|
| The key that ends a line | `enter` | `return`, `enter` |
| The key that erases backward | `backspace` | `delete` |
| The key that erases forward | `delete` | `forwardDelete` |
| Insert | `insert` | — |
| Application (context menu) | `applications` | — |
| Print Screen, Scroll Lock, Pause, Num Lock | `printScreen`, `scrollLock`, `pause`, `numLock` | — |
| F21 to F24 | `f21` to `f24` | — |

**`delete` follows each platform's own documentation**, so it is a different key
on each: Windows calls the forward-erasing key Delete, and Apple calls the
backward-erasing key Delete (Command+Delete moves a file to the Trash). The
VoiceOver bridge refuses `delete` today because the name meant different keys on
its two readers; the platform owning the name ends that, and on macOS it presses
the key Apple calls Delete.

Further platforms add a column; a TalkBack bridge would bring Android's.

### 2.3 What a bridge refuses, pressing nothing

**The whole list is checked before the first press**, so a mistake in the third
id does not leave the first two pressed. A refusal names the token and says what
would be accepted:

| What was sent | The refusal says |
|---|---|
| A name from another platform (`windows+d` on macOS) | that `windows` is not a macOS key, and lists macOS's modifiers. It is not translated: Command sits where the Windows key does, but Command+D does not show the desktop. |
| A key the platform lacks (`insert` on macOS) | that the key does not exist on this platform. |
| A reader's own spelling (`NVDA+f7`, `vo+m`) | to write `sr`. |
| A `kb:` prefix | to drop it. |
| A character the active layout cannot produce | which character, and the layout. Unchanged from today. |
| `sr` when the reader's key cannot be resolved | why, by name. Unchanged from 13.25 on VoiceOver; on NVDA, `getNVDAModifierKeys()` always answers. |
| A name in no table | that the name is unknown, with the nearest listed names. |

### 2.4 Where the notation lives

The tables are data in `protocol.py`, published in `schema.json` under
`keyNotation`, so the Swift binding is checked against them by
`scripts/drift.py --swift` like every other part of the contract. Parsing is
`protocol.parse_gesture(gesture_id, platform)`, stdlib-only, which the NVDA
bridge gets with its synced copy of `protocol.py`. The VoiceOver bridge parses
in Swift against its binding's copy of the macOS table. The server never parses
a gesture id: it does not know the active keyboard layout, and the bridge does.

---

## Part 3 — `hello` reports the platform

- **`ReaderInfo` gains `platform`** — `windows` or `macos` — and
  **`platformVersion`**, the operating system's own description of itself:
  `winVersion.getWinVer()` on NVDA, `ProcessInfo.operatingSystemVersionString`
  on macOS. Both are required, added in place before the freeze.
- **`Platform` is an open enum** (spec 0060, 2.4): it flows from bridge to
  server, and a future `android` must not fail an older server's handshake.
- **`connect_reader` says it in a sentence**: "NVDA 2026.3.2 on Windows 11
  (24H2)". `screenreader://info` carries both fields.
- **The server's stance documents state the expectation**: using the reader as
  its user includes the platform's own shortcuts and conventions, and the
  platform's table is how to write them.

---

## Part 4 — what the agent reads

- **`press_gesture`'s description** says: keys as the platform's documentation
  writes them, `sr` for the reader's key, `+` for together, the list for a
  sequence, and that the bridge refuses and presses nothing rather than
  guessing. It points at `screenreader://key-notation`.
- **`screenreader://key-notation`** (new, a resource) serves the connected
  platform's table, or every table when no reader is connected, rendered from
  the contract's data.
- **NVDA's guidance is generated from NVDA's live bindings**, whose identifiers
  are NVDA's own (`kb:NVDA+f7`, `kb(laptop):…`). They are translated into the
  notation: the source and layout prefix dropped for the active layout, `NVDA`
  written `sr`, the remaining names checked against the Windows table.
- **VoiceOver's five guidance documents** are rewritten: `vo` becomes `sr`, and
  every example is checked against the macOS table.

`press_gesture`'s description changes, so after the build the maintainer runs
`/mcp reconnect screen-reader-testing` (already required by spec 0060).

---

## Part 5 — class/file layout

### 5.1 Shared contract

| File | Role | Change |
|---|---|---|
| `shared/screenreader_wire/protocol.py` | The contract. | `Platform` (open); `ReaderInfo.platform`, `platformVersion`; the key tables as data; `KeyChord` (modifiers, keys, whether `sr` is held), a frozen dataclass; `parse_gesture(gesture_id, platform) -> KeyChord`, raising `GestureNotationError`, a `ValidationError` whose message is 2.3's sentence. |
| `shared/screenreader_wire/schema.py` | Schema builder. | Publishes `keyNotation`. |
| `shared/tests/unit/test_protocol.py` | Tests. | Every row of 2.2 and 2.3, per platform. |
| `scripts/drift.py`, `scripts/swift_wire_binding.py` | Gates. | The Swift macOS table against `keyNotation`. |

### 5.2 The NVDA bridge

| File | Role | Change |
|---|---|---|
| `domain/ports/gesture_sender.py` | Port. | `press(chord: KeyChord)` replaces `press(gesture_id: str)`. Every fake and caller changes; `findReferences` on the port is the blast radius. |
| `domain/controllers/commands/press_gesture.py` | Controller. | Parses every id with `Platform.WINDOWS` before pressing any. |
| `adapters/keyboard_gesture_name.py` | Pure adapter helper. | `nvda_name(chord) -> str`: `sr` to `NVDA`, `win` to `windows`, synonyms to NVDA's names, modifiers first. |
| `adapters/nvda_gesture_sender.py` | Leaf adapter. | Takes a `KeyChord`. |
| `domain/entities/reader_guidance.py` | Entity. | Translates NVDA's identifiers into the notation. |
| `domain/controllers/commands/registry.py` | Controller wiring. | `ReaderInfo` with the platform and its version, handed in by `plugin.py`. |
| `plugin.py` | NVDA edge. | Reads `winVersion.getWinVer()`. |

### 5.3 The VoiceOver bridge

| File | Role | Change |
|---|---|---|
| `Sources/ScreenReaderWire/KeyNotation.swift` (new) | Binding. | The macOS table, gated against the schema. |
| `Sources/ScreenReaderWire/Platform.swift` (new), `Hello.swift` | Binding. | `Platform`, `ReaderInfo`'s two fields. |
| `Sources/VoiceOverBridgeDomain/Entities/Keystroke.swift` | Entity. | Parses against `KeyNotation`: `sr` replaces `vo`; `command`, `cmd`, `option`; `delete` presses the backward-erasing key; keypad keys; refusals per 2.3. |
| `Sources/VoiceOverBridgeDomain/Entities/CommandVocabulary.swift` | Entity. | `kb:` refused with its correction. |
| `Sources/VoiceOverBridgeDomain/Entities/Documents/*.md` | Documents. | `sr`, checked against the table. |
| `Controllers/Commands/Registry.swift` | Controller wiring. | `ReaderInfo` with the platform and its version. |

### 5.4 The server

| File | Role | Change |
|---|---|---|
| `domain/entities/reader_session.go` | Entity. | `Platform`, `PlatformVersion`. |
| `adapters/bridge/handshake.go` | Adapter. | Copies them. |
| `domain/controllers/tools/connect_reader.go` | Controller. | The sentence of 3. |
| `domain/controllers/tools/press_gesture.go` | Controller. | The description of Part 4. |
| `adapters/mcp/key_notation_resource.go` (new) | Adapter. | Serves `screenreader://key-notation`, from the generated binding's tables. |
| `domain/entities/documents/*-stance.md` | Documents. | The platform expectation. |
| `tools/wiregen/main.go`, `adapters/wire/wire.gen.go` | Generator, generated. | `keyNotation` and `Platform`. |

---

## Part 6 — what is deliberately not built

- **Touch, braille display keys, or any source but the keyboard.**
- **Translating a shortcut between platforms.** A shortcut is the agent's to
  know; the notation only names keys.
- **Holding a key down, or repeating one.** Each is a feature name of its own
  when it comes (`input.keys.hold`, spec 0060).
- **Linux.** It brings its own column, and `super` with it.

## Part 7 — honest limits

- **Several keys at once on NVDA is not measured.** `fromName` holds every
  token but the last and presses the last (`keyboardHandler.py`, NVDA 2026.1),
  which should make `leftArrow+rightArrow` a chord; the live checklist measures
  it before the table promises it on Windows.
- **The macOS keypad is not measured** through the VoiceOver bridge, which has
  never pressed it.
- **Documentation does not always agree with itself**: Mac documentation writes
  both Command and Cmd, Return and Enter. The synonyms cover the spellings found
  so far; a new one is a table row, which the freeze allows as an addition only
  if an old bridge refusing it is acceptable — it is, since a refusal names the
  accepted spelling.

## Part 8 — live checklist

In the PR body, with spec 0060's:

- [ ] NVDA: `sr+f7` opens the elements list, and `["sr+control+shift+a", "m"]`
      opens the message dialog.
- [ ] NVDA: `windows+d` shows the desktop; `ctrl+l` and `control+l` both reach a
      browser's address bar.
- [ ] NVDA: `leftArrow+rightArrow` is pressed as a chord: measure what NVDA
      receives, and record it in the spec.
- [ ] NVDA: `NVDA+f7` is refused naming `sr`, and nothing is pressed;
      `["control+l", "nonsense"]` is refused and the first id is not pressed.
- [ ] `connect_reader` reports the platform and its version.
- [ ] macOS: `cmd+l` and `command+l` reach Safari's address bar; `windows+d` is
      refused listing macOS's modifiers; `delete` erases backward in a text field.
