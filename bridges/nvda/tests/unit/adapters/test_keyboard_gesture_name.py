# Unit tests for adapters/keyboard_gesture_name.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import pytest
from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.adapters.keyboard_gesture_name import notation_id, nvda_name

# Every name lower-cased is a key of vkCodes.byName in NVDA 2026.1, checked against ../nvda/source by hand.
NVDA_KEY_NAMES: dict[str, str] = {
	"space": "space",
	"tab": "tab",
	"escape": "escape",
	"leftArrow": "leftArrow",
	"rightArrow": "rightArrow",
	"upArrow": "upArrow",
	"downArrow": "downArrow",
	"home": "home",
	"end": "end",
	"pageUp": "pageUp",
	"pageDown": "pageDown",
	"capsLock": "capsLock",
	**{f"f{n}": f"f{n}" for n in range(1, 25)},
	"numpad0": "numpadInsert",
	**{f"numpad{n}": f"numpad{n}" for n in range(1, 10)},
	"numpadPlus": "numpadPlus",
	"numpadMinus": "numpadMinus",
	"numpadMultiply": "numpadMultiply",
	"numpadDivide": "numpadDivide",
	"numpadDecimal": "numpadDelete",
	"numpadEnter": "numpadEnter",
	"enter": "enter",
	"backspace": "backspace",
	"delete": "delete",
	"insert": "insert",
	"applications": "applications",
	"printScreen": "printScreen",
	"scrollLock": "scrollLock",
	"pause": "pause",
	"numLock": "numLock",
}

WINDOWS_KEYS = sorted(set(p.KEY_NOTATION[p.Platform.WINDOWS].keys.values()))


def _chord(gesture_id: str) -> p.KeyChord:
	return p.parse_gesture(gesture_id, p.Platform.WINDOWS, "nvda")


def test_the_table_covers_exactly_the_windows_keys() -> None:
	assert sorted(NVDA_KEY_NAMES) == WINDOWS_KEYS


@pytest.mark.parametrize("key", WINDOWS_KEYS)
def test_every_windows_key_has_nvdas_name(key: str) -> None:
	assert nvda_name(_chord(key)) == NVDA_KEY_NAMES[key]


@pytest.mark.parametrize("key", WINDOWS_KEYS)
def test_every_windows_key_comes_back_from_nvdas_name(key: str) -> None:
	assert notation_id(NVDA_KEY_NAMES[key].lower()) == key


@pytest.mark.parametrize(
	("gesture_id", "expected"),
	[
		("sr+f7", "NVDA+f7"),
		("nvda+f7", "NVDA+f7"),
		("win+d", "windows+d"),
		("ctrl+alt+shift+delete", "control+alt+shift+delete"),
		("control+plus", "control+plus"),
		("sr+control+shift+A", "NVDA+control+shift+a"),
		("windows", "windows"),
		("leftArrow+rightArrow", "leftArrow+rightArrow"),
		("sr+numpad0", "NVDA+numpadInsert"),
	],
)
def test_nvda_name(gesture_id: str, expected: str) -> None:
	assert nvda_name(_chord(gesture_id)) == expected


@pytest.mark.parametrize(
	("bound", "expected"),
	[
		("nvda+f7", "sr+f7"),
		("b+nvda", "sr+b"),
		("downarrow+nvda", "sr+downArrow"),
		("nvda+numpadminus+shift", "sr+shift+numpadMinus"),
		("alt+home+nvda", "sr+alt+home"),
		("nvda+numpaddelete", "sr+numpadDecimal"),
		("numpadinsert", "numpad0"),
		("control+plus", "control+plus"),
		("windows+d", "windows+d"),
		("escape", "escape"),
	],
)
def test_a_bound_identifier_in_the_notation(bound: str, expected: str) -> None:
	assert notation_id(bound) == expected


@pytest.mark.parametrize(
	"bound",
	[
		"leftcontrol",
		"nvda+numlocknumpad8",
		"nvda+numpaddecimal",
		"browserback",
		"nvda+somenewkey",
		"nvda+nvda",
	],
)
def test_a_binding_the_notation_cannot_spell_is_none(bound: str) -> None:
	assert notation_id(bound) is None
