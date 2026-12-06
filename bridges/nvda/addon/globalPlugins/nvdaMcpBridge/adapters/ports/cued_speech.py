# nvdaMcpBridge adapters -- the CuedSpeech seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter seam that plays a cue and then speaks its words to the person, past speech capture.
# USED BY: NvdaAnnouncer, NvdaSessionSignals, NvdaUserPrompter, NvdaConnectionPrompt and plugin.py.
# IMPLEMENTED BY: adapters/serial_cued_speech.py.

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Cue:
	#: Empty for a cue that only beeps.
	words: tuple[str, ...]
	hz: int
	ms: int
	gap_ms: int
	#: None repeats hz.
	second_hz: int | None = None


class CuedSpeech(ABC):
	@abstractmethod
	def play(self, cue: Cue) -> None:
		"""Call only on NVDA's main thread."""

	@abstractmethod
	def close(self) -> None:
		"""Drops the waiting cues and stops the playing one. Call only on NVDA's main thread."""
