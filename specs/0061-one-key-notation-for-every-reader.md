# 0061 — One key notation for every reader

Status: **agreed in conversation, 2026-12-04**, and implemented in the PR it
rides in. Board entry **11.41**. It goes together with [spec 0060](0060-a-bridge-lists-its-features.md)
(board entry **11.40**), in one PR, for the reason 0060 gives: both change the
contract before the freeze, and every half changes at once.

The one-line summary:

> **Keys are written the way the platform's own documentation writes them —
> `windows+d` on Windows, `command+q` on a Mac — plus one token, `sr`, for the
> screen reader's own key; and on connecting, the agent is told the machine it
> has landed on — operating system, language, keyboard layout — because using a
> screen reader as its user means knowing the system under it.**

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
  the NVDA key, the VO keys, JAWS's Insert, TalkBack's modifier. **Each reader's
  own spelling of it is accepted as an alias on that reader** — `NVDA` on NVDA,
  `vo` on VoiceOver — because its documentation writes it that way, by the same
  rule that accepts `windows` and `command` (answered in conversation,
  2026-12-04). On another reader the alias is refused: `NVDA+f7` on VoiceOver
  is told to write `sr` or `vo`.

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
| The screen reader's key | `sr`; on NVDA also `nvda` | `sr`; on VoiceOver also `vo` |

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
| Another reader's spelling (`NVDA+f7` on VoiceOver) | to write `sr`, or this reader's own alias. |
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

## Part 3 — `hello` describes the machine

Agreed in conversation: on connecting, the agent is told where it has landed —
the screen reader, the operating system and what else decides how the machine
behaves — before it does anything.

### 3.1 The wire

`HelloResult` gains **`machine`**, a `MachineInfo`, required, added in place
before the freeze:

| Field | What it is | NVDA bridge | VoiceOver bridge |
|---|---|---|---|
| `platform` | `windows` or `macos`; the open enum `Platform` (spec 0060, 2.4) | constant | constant |
| `platformVersion` | The operating system's own description of itself | `winVersion.getWinVer()` | `ProcessInfo.operatingSystemVersionString` |
| `language` | The reader's language, as a locale code (`pt_BR`) | `languageHandler.getLanguage()` | the system's preferred language |
| `keyboardLayout` | The active input layout's display name | Windows' active input layout | `TISCopyCurrentKeyboardInputSource`, which the bridge already reads to type characters |

The language matters because every speech check depends on it: an agent waiting
for "Address bar" from a reader speaking Portuguese waits forever. The layout
matters because it decides which characters can be typed and where punctuation
is. **How each bridge reads `language` and `keyboardLayout` is not measured**;
the live checklist measures it on NVDA, and a field a bridge cannot read is the empty
string, meaning "this bridge cannot tell", never a guess.

### 3.2 What the agent receives

**JSON fields hold the facts, and one sentence makes them hard to miss.** The
agent compares and branches on fields; a fact inside prose can only be parsed
back out, which breaks when the wording does. But `connect_reader`'s result
already carries some fifteen fields, and a reader can skip one, so the result
opens with a `summary` the server writes from the fields, so it can never
disagree with them:

```json
{
  "summary": "NVDA 2026.3.2 on Windows 11 (24H2), in Brazilian Portuguese, with the ABNT2 keyboard layout. Silent capture, as expert. It does not offer: …",
  "machine": {
    "platform": "windows",
    "platformVersion": "Windows 11 (24H2)",
    "language": "pt_BR",
    "keyboardLayout": "Portuguese (Brazil ABNT2)"
  },
  "reader": "nvda",
  "readerVersion": "2026.3.2",
  "features": ["input.keys", "…"]
}
```

- **`machine` is one object**, not four more flat fields, and
  `screenreader://info` carries the same object under the same name.
- **The sentence names what is not offered in words** (spec 0060, 4.4), so
  "does not offer braille" reads as a fact about the reader rather than a gap in
  the list.
- **The server's stance documents state the expectation**: using the reader as
  its user includes the platform's own shortcuts and conventions, in the
  reader's language, and the platform's table is how to write keys.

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
| `shared/screenreader_wire/protocol.py` | The contract. | `Platform` (open); `MachineInfo` and `HelloResult.machine`; the key tables as data; `KeyChord` (modifiers, keys, whether `sr` is held), a frozen dataclass; `parse_gesture(gesture_id, platform) -> KeyChord`, raising `GestureNotationError`, a `ValidationError` whose message is 2.3's sentence. |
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
| `domain/ports/machine_describer.py` (new) | Port. | `describe() -> MachineInfo`, read per `hello` because the layout can change between sessions. |
| `adapters/nvda_machine_describer.py` (new) | Leaf adapter. | `winVersion.getWinVer()`, `languageHandler.getLanguage()`, the active input layout's name. |
| the `hello` handler and `registry.py` | Controller. | Sends `machine`, from the port. |

### 5.3 The VoiceOver bridge

| File | Role | Change |
|---|---|---|
| `Sources/ScreenReaderWire/KeyNotation.swift` (new) | Binding. | The macOS table, gated against the schema. |
| `Sources/ScreenReaderWire/Platform.swift`, `MachineInfo.swift` (new), `Hello.swift` | Binding. | `Platform`, `MachineInfo`, `HelloResult.machine`. |
| `Sources/VoiceOverBridgeDomain/Entities/Keystroke.swift` | Entity. | Parses against `KeyNotation`: `sr` replaces `vo`; `command`, `cmd`, `option`; `delete` presses the backward-erasing key; keypad keys; refusals per 2.3. |
| `Sources/VoiceOverBridgeDomain/Entities/CommandVocabulary.swift` | Entity. | `kb:` refused with its correction. |
| `Sources/VoiceOverBridgeDomain/Entities/Documents/*.md` | Documents. | `sr`, checked against the table. |
| `Controllers/Commands/Registry.swift` | Controller wiring. | `MachineInfo`, from a new one-method port read per `hello`, its leaf reading the system and the input source. |

### 5.4 The server

| File | Role | Change |
|---|---|---|
| `domain/entities/reader_session.go` | Entity. | `Machine`: platform, its version, language, keyboard layout. |
| `adapters/bridge/handshake.go` | Adapter. | Copies them. |
| `domain/controllers/tools/connect_reader.go` | Controller. | `machine` and the `summary` sentence of 3.2. |
| `domain/controllers/tools/press_gesture.go` | Controller. | The description of Part 4. |
| `adapters/mcp/key_notation_resource.go` (new) | Adapter. | Serves `screenreader://key-notation`, from the generated binding's tables. |
| `domain/entities/documents/*-stance.md` | Documents. | The platform expectation. |
| `tools/wiregen/main.go`, `adapters/wire/wire.gen.go` | Generator, generated. | `keyNotation` and `Platform`. |

---

## Part 5a — amendments made while implementing (2026-12-04), each with its why

- **`parse_gesture(gesture_id, platform, reader)` takes the reader**, and
  `parse_gestures(ids, platform, reader)` checks a whole list. Why: accepting a
  reader's own alias and refusing another's (2.2, 2.3) needs to know which reader
  is parsing; the platform alone does not say.
- **`KeyChord` is `(modifiers, keys)`, with `sr` among the modifiers**, not a
  separate flag. Why: a bridge maps every modifier to its own name the same way,
  and `sr` is one more entry in that map.
- **The refusal reasons are a `GestureRefusal` enum**: `malformed`,
  `sourcePrefix`, `modifierAfterKey`, `repeated`, `notOnPlatform`,
  `otherReader` and `unknownName` from the parser, and `unreachableCharacter`
  and `readerKeyUnresolved` from a bridge. `invalidGesture`'s `data.reason` is
  one of them. The Swift bridge carries the same values in a domain entity,
  compared by hand rather than by a gate, since they are not in the schema.
- **The character check moves before the first press.** NVDA's `GestureSender`
  gains `unreachable(chord)` and VoiceOver's `KeyPresser` gains
  `unreachableCharacter(in:)`, so a character the layout cannot type refuses the
  whole list rather than stopping it part way, which 2.3 requires.
- **NVDA's guidance translation lives in the adapters, not in
  `domain/entities/reader_guidance.py`**: `keyboard_gesture_name.notation_id`,
  called by `NvdaGestureResolver`. Why: NVDA's identifiers are NVDA's
  vocabulary, which the domain never sees; a binding with no spelling in the
  notation (the left Control key alone) is left out rather than guessed.
- **NVDA presses the keypad by its Num Lock off names**, `numpad0` as
  `numpadInsert` and `numpadDecimal` as `numpadDelete`, the names NVDA's own
  desktop bindings use.
- **`press_gesture`'s description states the notation's rules and spells no
  combination.** The surface-text test (spec 0022 A.6) forbids a key
  combination or a reader's name in text read before a reader is chosen, and
  the rule stands: the examples live in `screenreader://key-notation`, which
  renders the connected platform's table.

## Part 6 — what is deliberately not built

- **Touch, braille display keys, or any source but the keyboard.**
- **Translating a shortcut between platforms.** A shortcut is the agent's to
  know; the notation only names keys.
- **Holding a key down, or repeating one.** Each is a feature name of its own
  when it comes (`input.keys.hold`, spec 0060).
- **Linux.** It brings its own column, and `super` with it.

## Part 7 — honest limits

- **Several keys at once reach NVDA as one key.** `fromName` holds every token
  but the last and presses the last (`keyboardHandler.py`, NVDA 2026.1), so
  `leftArrow+rightArrow` is a real chord at the keyboard: leftArrow is down
  while rightArrow is pressed. Measured on NVDA 2026.3.2 at log level `io`, NVDA
  records it as `Input: kb(desktop):+rightArrow`: NVDA has no name for a held key
  that is not a modifier, so it sees rightArrow alone, and the focused address
  bar received rightArrow ("desselecionado"). The notation can say the chord and
  the bridge presses it; NVDA cannot bind it, so a chord of plain keys is for
  an application that reads the held keys itself, never for an NVDA command.
- **The macOS keypad is not measured** through the VoiceOver bridge, which has
  never pressed it.
- **Nothing on macOS is checked live in this PR.** The macOS CI job builds and
  tests the VoiceOver bridge and drives the real server against it, which covers
  parsing and refusals; it cannot press a key into VoiceOver, so `delete`
  erasing backward, `cmd+l` reaching an address bar and how the bridge reads the
  language and the layout stay unmeasured until someone at a Mac checks them.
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
- [ ] NVDA: `NVDA+f7` and `sr+f7` both open the elements list; `vo+f7` is
      refused naming `sr`, and nothing is pressed; `["control+l", "nonsense"]`
      is refused and the first id is not pressed.
- [ ] NVDA: `connect_reader` opens with the summary, and `machine` holds the
      Windows version, NVDA's language and the active keyboard layout; switch
      the layout, reconnect, and it follows.
The macOS half has no live items (spec 0060, Part 8). What CI cannot drive is
stated in Part 7 rather than checked by hand.
