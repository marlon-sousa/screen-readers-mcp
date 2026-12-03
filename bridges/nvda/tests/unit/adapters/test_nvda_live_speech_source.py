# Unit tests for adapters/nvda_live_speech_source.py: what it records.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fakes.clock import FakeClock
from support import nvda_stubs

nvda_stubs.install()

from nvdaMcpBridge.adapters.nvda_live_speech_source import NvdaLiveSpeechSource
from nvdaMcpBridge.domain.entities.speech_buffer import SpeechBuffer


@pytest.fixture(autouse=True)
def clean_extension_points() -> Iterator[None]:
	yield
	nvda_stubs.reset()


def test_paused_recording_captures_nothing_until_resumed(clock: FakeClock) -> None:
	buffer = SpeechBuffer(clock, exact_finish=False)
	source = NvdaLiveSpeechSource()
	source.start(buffer, lambda: 0)
	handler = nvda_stubs.pre_speechQueued.handlers[0]

	source.pause_recording()
	handler(speechSequence=["my draft"])
	source.resume_recording()
	handler(speechSequence=["after the dialog"])

	assert [entry[0] for entry in buffer.entries_since(1)[0]] == ["after the dialog"]
	source.stop()
