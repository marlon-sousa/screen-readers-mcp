# nvdaMcpBridge adapters -- NvdaCueOutput: the CueOutput leaf.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing CueOutput with tones, wx timers, the live synth and two extension points.
# BUILT BY: plugin.py.
# USED BY: adapters/serial_cued_speech.py, through the CueOutput seam.
# getSynth().speak() bypasses the speak() filter, so the words are heard while silent mode suppresses
# captured speech. synthDoneSpeaking is notified on the synth's own thread, hence wx.CallAfter.

from __future__ import annotations

from collections.abc import Callable, Sequence

import synthDriverHandler
import tones
import wx
from speech.extensions import speechCanceled

from .ports.cue_output import CueOutput


class NvdaCueOutput(CueOutput):
	def __init__(self) -> None:
		self._callback: Callable[[], None] | None = None

	def beep(self, hz: int, ms: int) -> None:
		tones.beep(hz, ms)

	def call_later(self, ms: int, action: Callable[[], None]) -> Callable[[], None]:
		timer = wx.CallLater(ms, action)
		return timer.Stop

	def speak(self, words: Sequence[str]) -> bool:
		synth = synthDriverHandler.getSynth()
		if synth is None:
			return False
		# One speak() call, so the synth cannot interleave anything with the sequence.
		synth.speak(list(words))
		return True

	def watch_speech_end(self, callback: Callable[[], None]) -> None:
		if self._callback is None:
			# Extension points hold handlers weakly; a bound method of this long-lived object survives.
			synthDriverHandler.synthDoneSpeaking.register(self._on_speech_end)
			speechCanceled.register(self._on_speech_end)
		self._callback = callback

	def stop_watching_speech_end(self) -> None:
		if self._callback is None:
			return
		self._callback = None
		synthDriverHandler.synthDoneSpeaking.unregister(self._on_speech_end)
		speechCanceled.unregister(self._on_speech_end)

	def _on_speech_end(self) -> None:
		callback = self._callback
		if callback is not None:
			wx.CallAfter(callback)
