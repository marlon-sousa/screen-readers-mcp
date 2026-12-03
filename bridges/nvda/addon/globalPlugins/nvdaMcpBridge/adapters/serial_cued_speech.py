# nvdaMcpBridge adapters -- SerialCuedSpeech: one cue-and-speak announcement at a time.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing CuedSpeech as a queue: each cue starts once the one before it has been spoken.
# BUILT BY: plugin.py, once, shared by every caller.
# USED BY: NvdaAnnouncer, NvdaSessionSignals, NvdaUserPrompter and plugin.py, through the CuedSpeech seam.
# Main thread only, so it takes no lock.

from __future__ import annotations

from collections import deque
from collections.abc import Callable

from ..domain.ports.log import Log
from .ports.cue_output import CueOutput
from .ports.cued_speech import Cue, CuedSpeech

_BOUND_BASE_MS = 5000
_BOUND_MS_PER_CHARACTER = 100
_PREFIX = "nvdaMcpBridge: cue"


def _bound_ms(cue: Cue) -> int:
	characters = sum(len(word) for word in cue.words)
	return cue.gap_ms * 2 + _BOUND_BASE_MS + _BOUND_MS_PER_CHARACTER * characters


def _described(cue: Cue) -> str:
	second_hz = cue.second_hz if cue.second_hz is not None else cue.hz
	words = repr("".join(cue.words)) if cue.words else "no words"
	return f"{cue.hz}/{second_hz} Hz, {words}"


class SerialCuedSpeech(CuedSpeech):
	def __init__(self, output: CueOutput, log: Log) -> None:
		self._output = output
		self._log = log
		self._waiting: deque[tuple[int, Cue]] = deque()
		self._numbered = 0
		#: None while nothing is playing.
		self._playing: int | None = None
		self._stop_timers: list[Callable[[], None]] = []

	def play(self, cue: Cue) -> None:
		self._numbered += 1
		number = self._numbered
		self._waiting.append((number, cue))
		if self._playing is None:
			self._start_next()
		else:
			self._log.info(f"{_PREFIX} {number} waits for cue {self._playing}: {_described(cue)}")

	def close(self) -> None:
		dropped = len(self._waiting)
		self._waiting.clear()
		if self._playing is not None:
			self._log.info(f"{_PREFIX} {self._playing} ended: the bridge closed, dropping {dropped} waiting")
			self._finish()

	def _start_next(self) -> None:
		if not self._waiting:
			return
		number, cue = self._waiting.popleft()
		self._playing = number
		self._log.info(f"{_PREFIX} {number} starts: {_described(cue)}")
		if cue.words:
			bound = _bound_ms(cue)
			self._later(bound, lambda: self._end(number, f"its time limit of {bound} ms passed"))
		else:
			self._later(cue.gap_ms + cue.ms, lambda: self._end(number, "its tones played"))
		self._output.beep(cue.hz, cue.ms)
		second_hz = cue.second_hz if cue.second_hz is not None else cue.hz
		self._later(cue.gap_ms, lambda: self._output.beep(second_hz, cue.ms))
		if cue.words:
			self._later(cue.gap_ms * 2, lambda: self._speak(number, cue))

	def _later(self, ms: int, action: Callable[[], None]) -> None:
		self._stop_timers.append(self._output.call_later(ms, action))

	def _speak(self, number: int, cue: Cue) -> None:
		if number != self._playing:
			return
		self._output.watch_speech_end(lambda end: self._end(number, end.value))
		if self._output.speak(cue.words):
			self._log.info(f"{_PREFIX} {number} speaks")
		else:
			self._end(number, "there is no synth")

	def _end(self, number: int, why: str) -> None:
		"""A signal for a cue that has already ended arrives late through the main-thread queue."""
		if number != self._playing:
			return
		self._log.info(f"{_PREFIX} {number} ended: {why}")
		self._finish()
		self._start_next()

	def _finish(self) -> None:
		self._playing = None
		self._output.stop_watching_speech_end()
		for stop in self._stop_timers:
			stop()
		self._stop_timers = []
