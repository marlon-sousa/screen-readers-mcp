# nvdaMcpBridge tests -- unit tests for the TlsConsent entity.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from datetime import date

import pytest
from nvdaMcpBridge.domain.entities.connection_mode import ConnectionMode
from nvdaMcpBridge.domain.entities.tls_consent import StartRoute, StartStep, TlsConsent

ACCEPTED = TlsConsent(date(2026, 12, 4))
NEVER = TlsConsent(None)


@pytest.mark.parametrize("consent", [ACCEPTED, NEVER])
def test_the_named_pipe_starts_by_hand_without_asking(consent: TlsConsent) -> None:
	assert consent.before_start(ConnectionMode.NAMED_PIPE, StartRoute.BY_HAND) is StartStep.START


@pytest.mark.parametrize("consent", [ACCEPTED, NEVER])
def test_an_automatic_start_on_the_named_pipe_is_announced_and_needs_no_acceptance(
	consent: TlsConsent,
) -> None:
	step = consent.before_start(ConnectionMode.NAMED_PIPE, StartRoute.AUTOMATIC)
	assert step is StartStep.START_AND_ANNOUNCE


def test_a_start_by_hand_in_tls_asks_until_the_warning_is_accepted() -> None:
	assert NEVER.before_start(ConnectionMode.TLS, StartRoute.BY_HAND) is StartStep.ASK_FIRST


def test_a_start_by_hand_in_tls_starts_once_the_warning_is_accepted() -> None:
	assert ACCEPTED.before_start(ConnectionMode.TLS, StartRoute.BY_HAND) is StartStep.START


def test_an_automatic_start_in_tls_is_refused_without_a_stored_acceptance() -> None:
	assert NEVER.before_start(ConnectionMode.TLS, StartRoute.AUTOMATIC) is StartStep.REFUSE


def test_an_automatic_start_in_tls_is_announced_every_time() -> None:
	assert ACCEPTED.before_start(ConnectionMode.TLS, StartRoute.AUTOMATIC) is StartStep.START_AND_ANNOUNCE


@pytest.mark.parametrize("consent", [ACCEPTED, NEVER])
def test_ticking_auto_start_asks_in_tls_even_when_accepted(consent: TlsConsent) -> None:
	assert consent.asks_when_auto_start_ticked(ConnectionMode.TLS)


@pytest.mark.parametrize("consent", [ACCEPTED, NEVER])
def test_ticking_auto_start_on_the_named_pipe_asks_nothing(consent: TlsConsent) -> None:
	assert not consent.asks_when_auto_start_ticked(ConnectionMode.NAMED_PIPE)
