# nvdaMcpBridge domain -- AgentLayer: what the key after the agent-layer gesture means.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, whether the agent layer is armed and which act a key chooses inside it.
# BUILT BY: plugin.py, one per GlobalPlugin.
# USED BY: plugin.py, which arms it on the gesture and asks it about every key while it is armed.

from __future__ import annotations

import enum


class LayerAct(enum.Enum):
	ACKNOWLEDGE = "acknowledge"
	MESSAGE = "message"
	CONFIGURE = "configure"
	START_OR_STOP = "startOrStop"
	PANIC = "panic"
	#: The only act that keeps the layer armed.
	HELP = "help"
	LEAVE = "leave"
	LEAVE_WITH_ERROR = "leaveWithError"


#: Keys as NVDA's keyboard gesture identifiers name them, after the ``kb:`` source.
_ACTS: dict[str, LayerAct] = {
	"a": LayerAct.ACKNOWLEDGE,
	"m": LayerAct.MESSAGE,
	"c": LayerAct.CONFIGURE,
	"s": LayerAct.START_OR_STOP,
	"p": LayerAct.PANIC,
	"h": LayerAct.HELP,
	"escape": LayerAct.LEAVE,
}


class AgentLayer:
	def __init__(self) -> None:
		self._armed = False

	@property
	def armed(self) -> bool:
		return self._armed

	def arm(self) -> None:
		self._armed = True

	def press(self, key: str) -> LayerAct:
		"""An empty key is a gesture that is not a key, and leaves with an error like any unbound key."""
		act = _ACTS.get(key.lower(), LayerAct.LEAVE_WITH_ERROR)
		if act is not LayerAct.HELP:
			self._armed = False
		return act
