# nvdaMcpBridge adapters -- translate between the wire's key notation and NVDA's key names.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: the pure key-name translation behind NvdaGestureSender and NvdaGestureResolver.
# USED BY: adapters/nvda_gesture_sender.py; adapters/nvda_gesture_resolver.py.

from __future__ import annotations

from .. import protocol

#: The NVDA 2026.1 names, from keyboardHandler.VK_NVDA, VK_WIN and vkCodes.byCode.
_MODIFIERS: dict[str, str] = {
	protocol.READER_KEY: "NVDA",
	"control": "control",
	"alt": "alt",
	"shift": "shift",
	"windows": "windows",
}

#: Keypad keys take vkCodes' Num Lock off names, the ones NVDA's own desktop bindings use.
_RENAMED_KEYS: dict[str, str] = {
	"+": "plus",
	"numpad0": "numpadInsert",
	"numpadDecimal": "numpadDelete",
}


def nvda_name(chord: protocol.KeyChord) -> str:
	"""The name KeyboardInputGesture.fromName presses for ``chord``.

	fromName in NVDA 2026.1 holds every token but the last and presses the last, so several keys become
	one key pressed with the others held.
	"""
	modifiers = [_MODIFIERS[modifier] for modifier in chord.modifiers]
	keys = [_RENAMED_KEYS.get(key, key) for key in chord.keys]
	return "+".join(modifiers + keys)


_NOTATION_MODIFIERS: dict[str, str] = {name.lower(): modifier for modifier, name in _MODIFIERS.items()}

_NOTATION_KEYS: dict[str, str] = {
	**{
		key.lower(): key
		for key in protocol.KEY_NOTATION[protocol.Platform.WINDOWS].keys.values()
		if key not in _RENAMED_KEYS
	},
	**{name.lower(): key for key, name in _RENAMED_KEYS.items()},
}


def notation_id(nvda_keys: str) -> str | None:
	"""NVDA's bound key names, without the ``kb:`` source, as a gesture id ``pressGesture`` accepts.

	None means the binding has no spelling in the notation, such as one naming the left Control key alone.
	"""
	modifiers: list[str] = []
	keys: list[str] = []
	for token in nvda_keys.split("+"):
		lowered = token.lower()
		modifier = _NOTATION_MODIFIERS.get(lowered)
		if modifier is not None:
			modifiers.append(modifier)
		elif lowered in _NOTATION_KEYS:
			keys.append("plus" if _NOTATION_KEYS[lowered] == "+" else _NOTATION_KEYS[lowered])
		elif len(token) == 1:
			keys.append(lowered)
		else:
			return None
	order = list(_MODIFIERS)
	gesture_id = "+".join(sorted(modifiers, key=order.index) + keys)
	try:
		protocol.parse_gesture(gesture_id, protocol.Platform.WINDOWS, "nvda")
	except protocol.GestureNotationError:
		return None
	return gesture_id
