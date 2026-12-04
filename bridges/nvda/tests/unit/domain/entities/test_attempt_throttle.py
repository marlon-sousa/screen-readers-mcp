# nvdaMcpBridge tests -- unit tests for the AttemptThrottle entity.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import pytest
from fakes.clock import FakeClock
from nvdaMcpBridge.domain.entities.attempt_throttle import AttemptThrottle

ADDRESS = "192.168.1.20"


@pytest.fixture
def throttle(clock: FakeClock) -> AttemptThrottle:
	return AttemptThrottle(clock)


def test_the_first_attempt_from_an_address_is_admitted(throttle: AttemptThrottle) -> None:
	assert throttle.admit(ADDRESS) is True


def test_a_second_attempt_within_ten_seconds_is_held_back(
	throttle: AttemptThrottle, clock: FakeClock
) -> None:
	throttle.admit(ADDRESS)
	clock.advance(9.9)
	assert throttle.admit(ADDRESS) is False


def test_an_attempt_ten_seconds_after_the_last_announcement_is_admitted(
	throttle: AttemptThrottle, clock: FakeClock
) -> None:
	throttle.admit(ADDRESS)
	clock.advance(10.0)
	assert throttle.admit(ADDRESS) is True


def test_held_back_attempts_do_not_extend_the_quiet(throttle: AttemptThrottle, clock: FakeClock) -> None:
	throttle.admit(ADDRESS)
	for _ in range(9):
		clock.advance(1.0)
		assert throttle.admit(ADDRESS) is False
	clock.advance(1.0)
	assert throttle.admit(ADDRESS) is True


def test_addresses_are_throttled_apart(throttle: AttemptThrottle) -> None:
	throttle.admit(ADDRESS)
	assert throttle.admit("192.168.1.21") is True
	assert throttle.admit("this machine") is True
