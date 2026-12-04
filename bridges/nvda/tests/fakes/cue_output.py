# nvdaMcpBridge tests -- FakeCueOutput, standing in for the CueOutput seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from nvdaMcpBridge.adapters.ports.cue_output import CueOutput, SpeechEnd


@dataclass
class _Timer:
	due_ms: int
	order: int
	action: Callable[[], None]
	stopped: bool = field(default=False)


class FakeCueOutput(CueOutput):
	"""Timers run on a virtual clock that moves only through advance()."""

	def __init__(self, *, has_synth: bool = True) -> None:
		self.has_synth = has_synth
		self.now_ms = 0
		#: (virtual ms, "beep 440" or "say <words>"), in the order they happened.
		self.events: list[tuple[int, str]] = []
		self.watcher: Callable[[SpeechEnd], None] | None = None
		self.watchers_given: list[Callable[[SpeechEnd], None]] = []
		self._timers: list[_Timer] = []
		self._order = 0

	def beep(self, hz: int, ms: int) -> None:
		self.events.append((self.now_ms, f"beep {hz}"))

	def call_later(self, ms: int, action: Callable[[], None]) -> Callable[[], None]:
		self._order += 1
		timer = _Timer(self.now_ms + ms, self._order, action)
		self._timers.append(timer)

		def stop() -> None:
			timer.stopped = True

		return stop

	def speak(self, words: Sequence[str]) -> bool:
		if not self.has_synth:
			return False
		self.events.append((self.now_ms, "say " + "".join(words)))
		return True

	def watch_speech_end(self, callback: Callable[[SpeechEnd], None]) -> None:
		self.watcher = callback
		self.watchers_given.append(callback)

	def stop_watching_speech_end(self) -> None:
		self.watcher = None

	def finish_speaking(self) -> None:
		"""The synth reports done, as the leaf delivers it: only while watched."""
		if self.watcher is not None:
			self.watcher(SpeechEnd.FINISHED)

	def cancel_speech(self) -> None:
		if self.watcher is not None:
			self.watcher(SpeechEnd.CANCELLED)

	def advance(self, ms: int) -> None:
		until = self.now_ms + ms
		while True:
			due = [t for t in self._timers if not t.stopped and t.due_ms <= until]
			if not due:
				break
			timer = min(due, key=lambda t: (t.due_ms, t.order))
			self._timers.remove(timer)
			self.now_ms = timer.due_ms
			timer.action()
		self.now_ms = until

	def pending_timers(self) -> int:
		return sum(1 for t in self._timers if not t.stopped)

	def said(self) -> list[str]:
		return [event for _, event in self.events if event.startswith("say ")]
