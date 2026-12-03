# nvdaMcpBridge tests -- unit tests for the AuthLockout entity.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import pytest
from fakes.clock import FakeClock
from nvdaMcpBridge.domain.entities.auth_lockout import AuthLockout

ADDRESS = "192.168.1.20"


@pytest.fixture
def lockout(clock: FakeClock) -> AuthLockout:
	return AuthLockout(clock)


def _fail(lockout: AuthLockout, times: int, address: str = ADDRESS) -> list[float | None]:
	return [lockout.record_failure(address) for _ in range(times)]


def test_an_unknown_address_is_not_locked_out(lockout: AuthLockout) -> None:
	assert lockout.retry_after(ADDRESS) is None


def test_four_failures_lock_nothing(lockout: AuthLockout) -> None:
	assert _fail(lockout, 4) == [None] * 4
	assert lockout.retry_after(ADDRESS) is None


def test_the_fifth_consecutive_failure_locks_the_address_for_a_minute(lockout: AuthLockout) -> None:
	assert _fail(lockout, 5)[-1] == 60.0
	assert lockout.retry_after(ADDRESS) == 60.0


def test_the_lockout_counts_down_and_ends(lockout: AuthLockout, clock: FakeClock) -> None:
	_fail(lockout, 5)
	clock.advance(45.0)
	assert lockout.retry_after(ADDRESS) == 15.0
	clock.advance(15.0)
	assert lockout.retry_after(ADDRESS) is None


def test_each_further_lockout_doubles(lockout: AuthLockout, clock: FakeClock) -> None:
	durations: list[float | None] = []
	for _ in range(4):
		durations.append(_fail(lockout, 5)[-1])
		clock.advance(10_000.0)
	assert durations == [60.0, 120.0, 240.0, 480.0]


def test_a_lockout_never_exceeds_an_hour(lockout: AuthLockout, clock: FakeClock) -> None:
	durations: list[float | None] = []
	for _ in range(10):
		durations.append(_fail(lockout, 5)[-1])
		clock.advance(10_000.0)
	assert max(d for d in durations if d is not None) == 3600.0
	assert durations[-1] == 3600.0


def test_a_success_clears_the_record(lockout: AuthLockout, clock: FakeClock) -> None:
	_fail(lockout, 5)
	clock.advance(61.0)
	lockout.record_success(ADDRESS)
	assert _fail(lockout, 5)[-1] == 60.0


def test_a_success_resets_the_consecutive_count(lockout: AuthLockout) -> None:
	_fail(lockout, 4)
	lockout.record_success(ADDRESS)
	assert _fail(lockout, 4) == [None] * 4


def test_addresses_are_counted_apart(lockout: AuthLockout) -> None:
	_fail(lockout, 5)
	assert lockout.retry_after("192.168.1.21") is None
	assert _fail(lockout, 4, "192.168.1.21") == [None] * 4
