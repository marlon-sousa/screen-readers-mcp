# nvdaMcpBridge adapters -- NvdaGestureSender: inject a keypress the way NVDA sees one.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing GestureSender.
# BUILT BY: adapters/nvda_adapter_factory.py.
# USED BY: the Session, answering pressGesture.
# A gesture must be emulated on NVDA's main thread. In NVDA 2026.1 emulateGesture waits for the
# injection to finish, so once _emulate has run the keypress has reached NVDA.
# An unknown key or an emulation failure is a GestureError, which fails the command, not the session.

from __future__ import annotations

import threading

import inputCore
import winUser
import wx
from keyboardHandler import KeyboardInputGesture, getInputHkl

from .. import protocol
from ..domain.ports.gesture_sender import GestureError, GestureSender
from .keyboard_gesture_name import nvda_name
from .nvda_main_thread import run_on_main

DEFAULT_GESTURE_TIMEOUT: float = 10.0


class NvdaGestureSender(GestureSender):
	def __init__(self, *, timeout: float = DEFAULT_GESTURE_TIMEOUT) -> None:
		self._timeout = timeout

	def unreachable(self, chord: protocol.KeyChord) -> str | None:
		characters = [key for key in chord.keys if len(key) == 1]
		if not characters:
			return None
		try:
			return run_on_main(lambda: _first_unreachable(characters), block=True)
		except Exception:
			# The press itself still fails cleanly if the layout really lacks the character.
			return None

	def press(self, chord: protocol.KeyChord) -> None:
		name = nvda_name(chord)
		try:
			gesture = KeyboardInputGesture.fromName(name)
		except Exception as exc:
			raise GestureError(f"NVDA cannot press {name!r}: {exc!r}") from exc

		done = threading.Event()
		failure: list[BaseException] = []

		def _emulate() -> None:
			try:
				inputCore.manager.emulateGesture(gesture)
			except Exception as exc:
				failure.append(exc)
			finally:
				done.set()

		wx.CallAfter(_emulate)
		if not done.wait(self._timeout):
			raise GestureError(f"gesture {name!r} timed out after {self._timeout}s")
		if failure:
			raise GestureError(f"gesture {name!r} failed: {failure[0]}") from failure[0]


def _first_unreachable(characters: list[str]) -> str | None:
	"""winUser.VkKeyScanEx raises LookupError in NVDA 2026.1 when the layout has no key for a character."""
	hkl = getInputHkl()
	for character in characters:
		try:
			winUser.VkKeyScanEx(character, hkl)
		except LookupError:
			return character
	return None
