# nvdaMcpBridge adapters -- SerialCuedSpeech: one cue-and-speak announcement at a time.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing CuedSpeech as a queue: each cue starts once the one before it has been spoken.
# BUILT BY: plugin.py, once, shared by every caller.
# USED BY: NvdaAnnouncer, NvdaSessionSignals, NvdaUserPrompter and plugin.py, through the CuedSpeech seam.
# Main thread only, so it takes no lock.

from __future__ import annotations

from collections import deque
from collections.abc import Callable

from .ports.cue_output import CueOutput
from .ports.cued_speech import Cue, CuedSpeech

_BOUND_BASE_MS = 5000
_BOUND_MS_PER_CHARACTER = 100


def _bound_ms(cue: Cue) -> int:
	characters = sum(len(word) for word in cue.words)
	return cue.gap_ms * 2 + _BOUND_BASE_MS + _BOUND_MS_PER_CHARACTER * characters


class SerialCuedSpeech(CuedSpeech):
	def __init__(self, output: CueOutput) -> None:
		self._output = output
		self._waiting: deque[Cue] = deque()
		self._turns = 0
		#: None while nothing is playing.
		self._playing: int | None = None
		self._stop_timers: list[Callable[[], None]] = []

	def play(self, cue: Cue) -> None:
		self._waiting.append(cue)
		if self._playing is None:
			self._start_next()

	def close(self) -> None:
		self._waiting.clear()
		if self._playing is not None:
			self._finish()

	def _start_next(self) -> None:
		if not self._waiting:
			return
		cue = self._waiting.popleft()
		self._turns += 1
		turn = self._turns
		self._playing = turn
		end_ms = cue.gap_ms + cue.ms if not cue.words else _bound_ms(cue)
		self._later(end_ms, lambda: self._end(turn))
		self._output.beep(cue.hz, cue.ms)
		second_hz = cue.second_hz if cue.second_hz is not None else cue.hz
		self._later(cue.gap_ms, lambda: self._output.beep(second_hz, cue.ms))
		if cue.words:
			self._later(cue.gap_ms * 2, lambda: self._speak(turn, cue))

	def _later(self, ms: int, action: Callable[[], None]) -> None:
		self._stop_timers.append(self._output.call_later(ms, action))

	def _speak(self, turn: int, cue: Cue) -> None:
		if turn != self._playing:
			return
		self._output.watch_speech_end(lambda: self._end(turn))
		if not self._output.speak(cue.words):
			self._end(turn)

	def _end(self, turn: int) -> None:
		"""A signal for a turn that has already ended arrives late through the main-thread queue."""
		if turn != self._playing:
			return
		self._finish()
		self._start_next()

	def _finish(self) -> None:
		self._playing = None
		self._output.stop_watching_speech_end()
		for stop in self._stop_timers:
			stop()
		self._stop_timers = []
