# nvdaMcpBridge tests -- FakeGestureSender, standing in for the GestureSender port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# Chords are keyed by their canonical spelling, modifiers then keys joined by "+", such as "sr+f7".
# On a scripted press, feeds the scripted speech into the FakeSpeechSource's buffer, as NVDA's speech would.

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from nvdaMcpBridge.domain.ports.gesture_sender import GestureError, GestureSender

if TYPE_CHECKING:
	from nvdaMcpBridge import protocol

	from .speech_source import FakeSpeechSource


def spelling(chord: protocol.KeyChord) -> str:
	return "+".join((*chord.modifiers, *chord.keys))


class FakeGestureSender(GestureSender):
	def __init__(
		self,
		source: FakeSpeechSource,
		*,
		reject: Sequence[str] | None = None,
		speech: Mapping[str, Sequence[str]] | None = None,
	) -> None:
		self._source = source
		self._reject = set(reject or ())
		self._speech = {gid: list(lines) for gid, lines in (speech or {}).items()}
		self.pressed: list[str] = []
		#: Spellings that raise a non-GestureError exception.
		self.boom: set[str] = set()
		#: Characters the fake layout has no key for.
		self.missing_characters: set[str] = set()

	def unreachable(self, chord: protocol.KeyChord) -> str | None:
		for key in chord.keys:
			if key in self.missing_characters:
				return key
		return None

	def press(self, chord: protocol.KeyChord) -> None:
		name = spelling(chord)
		if name in self._reject:
			raise GestureError(f"NVDA cannot press {name!r}")
		if name in self.boom:
			raise RuntimeError(f"unexpected fault pressing {name!r}")
		self.pressed.append(name)
		lines = self._speech.get(name)
		if not lines:
			return
		buffer = self._source.buffer
		assert buffer is not None, "a scripted gesture spoke before the source was started"
		for line in lines:
			buffer.append([line])
		buffer.notify_finished()
