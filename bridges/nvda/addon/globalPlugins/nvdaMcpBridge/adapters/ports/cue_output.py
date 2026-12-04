# nvdaMcpBridge adapters -- the CueOutput seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter seam over NVDA's tones, wx timers, the live synth and its end-of-speech notifications.
# USED BY: adapters/serial_cued_speech.py.
# IMPLEMENTED BY: adapters/nvda_cue_output.py and tests/fakes/cue_output.py.
# Every method is called on NVDA's main thread, and every callback is delivered there.

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from enum import Enum


class SpeechEnd(Enum):
	FINISHED = "the synth finished speaking"
	CANCELLED = "speech was cancelled"


class CueOutput(ABC):
	@abstractmethod
	def beep(self, hz: int, ms: int) -> None: ...

	@abstractmethod
	def call_later(self, ms: int, action: Callable[[], None]) -> Callable[[], None]:
		"""Returns a function that stops the timer; calling it after the timer has fired does nothing."""

	@abstractmethod
	def speak(self, words: Sequence[str]) -> bool:
		"""False when there is no synthesizer, so nothing was spoken."""

	@abstractmethod
	def watch_speech_end(self, callback: Callable[[SpeechEnd], None]) -> None:
		"""Calls back with which of the two ended the speech; replaces any earlier callback."""

	@abstractmethod
	def stop_watching_speech_end(self) -> None: ...
