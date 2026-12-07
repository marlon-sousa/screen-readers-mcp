# nvdaMcpBridge adapters -- NvdaSessionSignals: the start/end session beeps.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing SessionSignals: ascending tones and the persona on start, descending at teardown,
# all played through the shared CuedSpeech.
# BUILT BY: plugin.py, with the shared CuedSpeech.
# USED BY: the Session.
# Marshalled to NVDA's main thread.

from __future__ import annotations

from ..domain.ports.session_signals import SessionSignals
from .nvda_main_thread import run_on_main
from .ports.cued_speech import Cue, CuedSpeech

_LOW_HZ = 440
_HIGH_HZ = 660
_TONE_MS = 180
#: Must exceed _TONE_MS: back-to-back beeps on the same player swallow the first.
_GAP_MS = 300


class NvdaSessionSignals(SessionSignals):
	def __init__(self, cued_speech: CuedSpeech) -> None:
		self._cued_speech = cued_speech

	def session_started(self, persona: str, observe: bool = False) -> None:
		run_on_main(lambda: self._started(persona, observe))

	def session_ended(self) -> None:
		run_on_main(lambda: self._pair(_HIGH_HZ, _LOW_HZ))

	def _started(self, persona: str, observe: bool) -> None:
		if not persona and not observe:
			self._pair(_LOW_HZ, _HIGH_HZ)
			return
		if observe:
			# Translators: spoken when an MCP session starts in which the agent can only watch and
			# cannot type, press keys or change settings.
			spoken = _("MCP session open, observe only")
			if persona:
				# Translators: appended to the observe-only notice, naming what the agent declared it is
				# standing in for (for example "user" or "validator").
				spoken += _(", as {persona}").format(persona=persona)
		else:
			# Translators: spoken when an MCP session starts, naming what the agent
			# declared it is standing in for (for example "user" or "validator").
			spoken = _("MCP session open, as {persona}").format(persona=persona)
		self._cued_speech.play(Cue((spoken,), hz=_LOW_HZ, second_hz=_HIGH_HZ, ms=_TONE_MS, gap_ms=_GAP_MS))

	def _pair(self, first_hz: int, second_hz: int) -> None:
		self._cued_speech.play(Cue((), hz=first_hz, second_hz=second_hz, ms=_TONE_MS, gap_ms=_GAP_MS))
