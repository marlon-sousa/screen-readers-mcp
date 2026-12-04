# nvdaMcpBridge adapters -- NvdaLiveSpeechSource: live-mode speech capture.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing SpeechSource for live mode from pre_speechQueued; the real synth keeps talking.
# BUILT BY: adapters/nvda_adapter_factory.py.
# Live mode has no exact finish signal, so the SpeechBuffer's elapsed-time heuristic decides "finished".
# NVDA holds handlers weakly, so this instance must outlive its registration.

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from speech.extensions import pre_speechQueued

from ..domain.ports.speech_source import SpeechSource

if TYPE_CHECKING:
	from ..domain.entities.speech_buffer import SpeechBuffer


class NvdaLiveSpeechSource(SpeechSource):
	def __init__(self) -> None:
		self._buffer: SpeechBuffer | None = None
		self._log_position: Callable[[], int] = lambda: 0
		self._registered = False
		self._recording = True

	def start(self, buffer: SpeechBuffer, log_position: Callable[[], int]) -> None:
		self._buffer = buffer
		self._log_position = log_position
		pre_speechQueued.register(self._on_speech_queued)
		self._registered = True

	def stop(self) -> None:
		if self._registered:
			pre_speechQueued.unregister(self._on_speech_queued)
			self._registered = False
		self._buffer = None

	def suspend(self) -> None:
		"""No-op in live mode: nothing was ever suppressed."""

	def resume(self) -> None:
		"""No-op in live mode: nothing was ever suppressed."""

	def stop_suppressing(self) -> None:
		"""No-op in live mode: nothing was ever suppressed."""

	def resume_suppressing(self) -> None:
		"""No-op in live mode: nothing was ever suppressed."""

	def pause_recording(self) -> None:
		self._recording = False

	def resume_recording(self) -> None:
		self._recording = True

	def is_suppressing(self) -> bool:
		return False

	def _on_speech_queued(self, speechSequence: Any = None, **kwargs: Any) -> None:
		buffer = self._buffer
		if buffer is not None and speechSequence and self._recording:
			buffer.append(speechSequence, self._log_position())
