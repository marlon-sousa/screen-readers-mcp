# shared/ — the wire contract

The manual for this package. The repo-wide manual is the root
[`AGENTS.md`](../AGENTS.md); read that first, then this for what is specific to
`shared/`.

`shared/` is the canonical **stdlib-only** wire protocol (`screenreader-wire`):
envelope + per-command dataclasses + `from_dict` validator + JSON-lines
helpers, plus `schema.py`, which generates the published
[`specs/wire/v1/schema.json`](../specs/wire/v1/schema.json) from the dataclasses
and is **not** synced into the addon. It runs on desktop CPython and is
unit-tested once.

It is the one package both halves depend on, and neither half imports: the
bridge gets a verbatim *copy* of `protocol.py`, and the server generates its own
binding from the published schema. What is shared between implementations is the
contract, not code.

## Why the package is named for the contract

It is `screenreader_wire` — not `nvda_mcp_wire`, which it was until
**2026-08-29**, and not `wire` or `protocol`.

Named for the **contract** because the reader it used to be named after is only
the first binding of three: Python here, Go in `server/adapters/wire/` generated
from the schema, Swift in lane 3. Named at **length** because of invariant 1:
this package is copied verbatim into NVDA's interpreter, where it shares
`sys.modules` with every other add-on, so a short name is collision bait and a
collision there is not a name clash, it is somebody's screen reader. The module
inside it stays `protocol`, so both halves address the contract through a module
of that name.

Board entry **11.36**, [spec
0045](../specs/0045-a-wire-module-named-after-the-contract.md).

## Version 1 is frozen

**`PROTOCOL_VERSION` 1 is frozen at
[`specs/wire/v1/baseline.json`](../specs/wire/v1/baseline.json)**, a committed
copy of `schema.json` as last released — see
[`specs/wire/v1/protocol.md`](../specs/wire/v1/protocol.md) §4 and §8, and
[spec 0060](../specs/0060-a-bridge-lists-its-features.md). The server and each
bridge are released on their own cadence, so a user may run a newer server with
an older bridge or the reverse; from the release on, a changed shape breaks
software already in someone's hands. Against the baseline the contract may only
**grow**, and only in ways a peer released before the change never sees or
safely ignores.

**What may be added without a version bump:**

- **A new command, naming a feature the baseline does not have** — a new
  feature in an existing group (`query.navigator`) or in a new group. An older
  bridge never lists it, so the server never sends the command.
- **A new request field an older bridge would get wrong**, with a default, and
  declared with `requires(feature)` — the feature it extends plus one segment
  (`input.keys.hold`); the schema marks it `x-requires`. The server sends the
  field only to a bridge that listed that name.
- **A new field safe to ignore**, with a default, declared with `ignorable()`;
  the schema marks it `x-ignorable`. A new **result** field must be this kind,
  because the server that reads it may already be released.
- **A new value of an open enum** — `Feature`, `Platform` or `ErrorCode`, marked
  `x-open`. Every consumer keeps a value it does not know.
- **A new entry in `keyNotation`** — a key name or a synonym. An older bridge
  refuses it, and its refusal names the spelling it accepts.

**What may not**, and therefore needs `PROTOCOL_VERSION` 2 in a new
`specs/wire/v2/`: removing or renaming a command, a `$defs` type, a property, a
feature or a `keyNotation` entry; moving a command to a different feature;
changing a property's type; making an optional property required or adding a
required one; adding, removing or changing a default; removing an enum value, or
adding one to a **closed** enum (every enum but the three above); and setting
`additionalProperties` to anything but `true`. A new property with no
declaration fails too.

**`poe gate-freeze`** (part of `poe gates`, so of `poe dev` and CI) compares
`schema.json` with the baseline through `screenreader_wire/evolution.py` and
lists every violation. A change of meaning under an unchanged shape is invisible
to it; that is the reviewer's.

**Who moves the baseline.** Only `uv run poe freeze-wire`
(`scripts/freeze_wire.py`), which copies `schema.json` over `baseline.json`, and
only the PR that bumps a component's version for a release runs it, so "in the
baseline" means "something a released build may speak" — see
[spec 0012](../specs/0012-packaging-and-release.md). Never run it to make the
gate pass. **Until `0.1.0` is tagged, a hand edit to the baseline needs Marlon's
approval in conversation**, so a wire defect the alpha finds can still be fixed
in place; after `0.1.0` there is no such approval.

## The invariants that govern this package

Three of the root manual's hard invariants are about this directory, and they
are the reason it looks the way it does. They are stated there, not restated
here, so there is one copy to keep true:

- **Invariant 1 — `shared/screenreader_wire/protocol.py` stays stdlib-only.**
  It is copied verbatim into the addon and runs inside NVDA's interpreter,
  sharing `sys.modules` with every other addon.
- **Invariant 2 — the addon never edits its copied `protocol.py`.** Edit the
  canonical file here; the copy is a gitignored build artifact regenerated by
  `bridges/nvda/sync_shared.py`.
- **Invariant 4 — type hints everywhere, pyright strict.** This package is pure,
  so all of it is strict-checked; there is no exempt edge here.

Two root rules land here too: enumerations are `enum` (the wire enums
`CaptureMode` and `Command` are `enum.StrEnum` so JSON stays plain, while
`Request.cmd` stays a raw `str`; the three open enums are listed in
`OPEN_ENUMS`, and the validator keeps an unknown value of one as its string
instead of raising), and every import names its own file —
`from screenreader_wire.protocol import ...`, never a re-export facade, so both
halves address the wire contract through a module named `protocol`.

## Tests

`tests/unit/` mirrors the package file for file, exactly as the root manual
describes: `shared/tests/unit/test_protocol.py` ↔
`screenreader_wire/protocol.py`. The commands are `uv run poe shared` and
`uv run poe shared-types`; see
[`docs/dev-commands.md`](../docs/dev-commands.md) for what they run underneath.
