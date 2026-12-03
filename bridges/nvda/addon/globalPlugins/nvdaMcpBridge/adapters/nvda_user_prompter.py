# nvdaMcpBridge adapters -- NvdaUserPrompter: present prompts to the human.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing UserPrompter: a cue, then the question and instruction, via the live synth.
# BUILT BY: plugin.py, with the shared CuedSpeech.
# USED BY: AskUserHandler and session teardown.

from __future__ import annotations

from ..domain.ports.user_prompter import UserPrompter
from .nvda_main_thread import run_on_main
from .ports.cued_speech import Cue, CuedSpeech

_PROMPT_CUE_HZ = 440
_PROMPT_CUE_MS = 100
_PROMPT_CUE_GAP_MS = 160

#: The default agent-layer gesture: plugin.py binds it and the spoken instruction names it, so a
#: user who rebinds the script still hears this default.
AGENT_LAYER_GESTURE = "NVDA+control+shift+a"


class NvdaUserPrompter(UserPrompter):
	def __init__(self, cued_speech: CuedSpeech) -> None:
		self._cued_speech = cued_speech

	def present(self, prompt: str, ticket: str) -> None:
		# Translators: Spoken after an agent's question, naming the gesture that enters the agent layer and
		# the two keys that answer from it. {gesture} is a key combination, e.g. "NVDA control shift a".
		instruction = _("Press {gesture}, then A to acknowledge or M to answer.").format(
			gesture=AGENT_LAYER_GESTURE.replace("+", " ")
		)
		cue = Cue((prompt, " ", instruction), hz=_PROMPT_CUE_HZ, ms=_PROMPT_CUE_MS, gap_ms=_PROMPT_CUE_GAP_MS)
		run_on_main(lambda: self._cued_speech.play(cue))

	def cancel(self, ticket: str) -> None:
		# There is no dialog to close.
		pass
