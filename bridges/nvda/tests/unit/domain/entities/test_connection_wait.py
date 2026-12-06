# Unit tests for domain/entities/connection_wait.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.domain.entities.connection_wait import ConnectionWait, WaitOutcome

WAIT = ConnectionWait(started=100.0, seconds=60.0)


def test_it_keeps_waiting_until_an_answer_or_the_deadline() -> None:
	assert WAIT.outcome(None, 159.9) is None


def test_an_answer_decides_it() -> None:
	assert WAIT.outcome(True, 101.0) is WaitOutcome.ALLOWED
	assert WAIT.outcome(False, 101.0) is WaitOutcome.REFUSED


def test_the_deadline_without_an_answer_is_unanswered() -> None:
	assert WAIT.outcome(None, 160.0) is WaitOutcome.UNANSWERED


def test_an_answer_that_beats_the_check_of_the_deadline_still_counts() -> None:
	assert WAIT.outcome(True, 170.0) is WaitOutcome.ALLOWED


def test_a_closed_channel_wins_over_an_allow() -> None:
	assert WAIT.outcome(True, 101.0, channel_open=False) is WaitOutcome.WITHDRAWN
