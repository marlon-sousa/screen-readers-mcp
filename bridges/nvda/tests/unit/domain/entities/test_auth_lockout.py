# nvdaMcpBridge tests -- unit tests for the AuthLockout entity.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.domain.entities.auth_lockout import AuthLockout
from nvdaMcpBridge.domain.entities.blocked_address import BlockedAddress

ADDRESS = "192.168.1.20"


def _fail(lockout: AuthLockout, times: int, address: str = ADDRESS, now: float = 100.0) -> list[object]:
	return [lockout.record_failure(address, now) for _ in range(times)]


def test_an_unknown_address_is_not_blocked() -> None:
	assert AuthLockout().is_blocked(ADDRESS) is False


def test_four_wrong_passwords_block_nothing() -> None:
	lockout = AuthLockout()
	assert _fail(lockout, 4) == [None] * 4
	assert lockout.is_blocked(ADDRESS) is False


def test_the_fifth_consecutive_wrong_password_blocks_the_address() -> None:
	lockout = AuthLockout()
	assert _fail(lockout, 5, now=1000.0)[-1] == BlockedAddress(
		ADDRESS, blocked_at=1000.0, last_attempt=1000.0
	)
	assert lockout.is_blocked(ADDRESS) is True


def test_a_block_never_ends_by_itself() -> None:
	lockout = AuthLockout()
	_fail(lockout, 5)
	lockout.record_failure("192.168.1.21", 10_000_000.0)
	assert lockout.is_blocked(ADDRESS) is True


def test_a_correct_password_resets_the_count() -> None:
	lockout = AuthLockout()
	_fail(lockout, 4)
	lockout.record_success(ADDRESS)
	assert _fail(lockout, 4) == [None] * 4
	assert lockout.is_blocked(ADDRESS) is False


def test_addresses_are_counted_apart() -> None:
	lockout = AuthLockout()
	_fail(lockout, 4)
	assert _fail(lockout, 4, "192.168.1.21") == [None] * 4
	assert lockout.record_failure(ADDRESS, 1.0) is not None


def test_a_blocked_attempt_updates_only_the_last_attempt() -> None:
	lockout = AuthLockout()
	_fail(lockout, 5, now=1000.0)
	lockout.record_blocked_attempt(ADDRESS, 2000.0)
	assert lockout.blocked() == [BlockedAddress(ADDRESS, blocked_at=1000.0, last_attempt=2000.0)]


def test_a_blocked_attempt_from_an_address_not_blocked_changes_nothing() -> None:
	lockout = AuthLockout()
	lockout.record_blocked_attempt(ADDRESS, 2000.0)
	assert lockout.blocked() == []


def test_it_starts_from_the_saved_blocks() -> None:
	saved = BlockedAddress(ADDRESS, blocked_at=1.0, last_attempt=2.0)
	lockout = AuthLockout([saved])
	assert lockout.is_blocked(ADDRESS) is True
	assert lockout.blocked() == [saved]


def test_unblock_lifts_the_block_and_starts_the_count_again() -> None:
	lockout = AuthLockout()
	_fail(lockout, 5)
	assert lockout.unblock(ADDRESS) is True
	assert lockout.is_blocked(ADDRESS) is False
	assert _fail(lockout, 4) == [None] * 4


def test_unblock_of_an_address_not_blocked_says_so() -> None:
	assert AuthLockout().unblock(ADDRESS) is False


def test_blocked_lists_the_newest_block_first() -> None:
	lockout = AuthLockout()
	_fail(lockout, 5, "10.0.0.1", now=1.0)
	_fail(lockout, 5, "10.0.0.3", now=3.0)
	_fail(lockout, 5, "10.0.0.2", now=2.0)
	assert [r.address for r in lockout.blocked()] == ["10.0.0.3", "10.0.0.2", "10.0.0.1"]
