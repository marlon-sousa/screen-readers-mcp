# nvdaMcpBridge domain -- the GestureSender port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: domain port, injecting a keyboard gesture and blocking until NVDA processed it.
# USED BY: PressGestureHandler.
# IMPLEMENTED BY: adapters/nvda_gesture_sender.py; tests/fakes/gesture_sender.py.

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
	from ...protocol import KeyChord


class GestureError(Exception):
	"""A gesture could not be emulated; the session survives it."""


class GestureSender(ABC):
	@abstractmethod
	def unreachable(self, chord: KeyChord) -> str | None:
		"""The first character in ``chord`` no key on the active layout types; None when each has one."""

	@abstractmethod
	def press(self, chord: KeyChord) -> None:
		"""Raises :class:`GestureError` if NVDA rejects the chord."""
