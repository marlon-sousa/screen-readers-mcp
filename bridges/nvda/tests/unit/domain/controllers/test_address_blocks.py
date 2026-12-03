# nvdaMcpBridge tests -- unit tests for the AddressBlocks controller.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import threading

import pytest
from fakes.blocked_address_store import FakeBlockedAddressStore
from fakes.clock import FakeClock
from fakes.log import FakeLog
from nvdaMcpBridge.domain.controllers.address_blocks import AddressBlocks
from nvdaMcpBridge.domain.entities.blocked_address import BlockedAddress

ADDRESS = "192.168.1.20"


@pytest.fixture
def wall_clock() -> FakeClock:
	return FakeClock(start=1_796_292_000.0)


def _block(blocks: AddressBlocks, address: str = ADDRESS) -> BlockedAddress | None:
	return [blocks.record_failure(address) for _ in range(5)][-1]


def test_it_starts_from_the_saved_blocks(wall_clock: FakeClock) -> None:
	saved = BlockedAddress(ADDRESS, blocked_at=1.0, last_attempt=2.0)
	blocks = AddressBlocks(wall_clock, FakeBlockedAddressStore([saved]), FakeLog())
	assert blocks.blocked() == [saved]


def test_an_unreadable_store_is_logged_and_read_as_empty(wall_clock: FakeClock) -> None:
	log = FakeLog()
	blocks = AddressBlocks(wall_clock, FakeBlockedAddressStore(unreadable=True), log)
	assert blocks.blocked() == []
	assert len(log.errors) == 1


def test_a_new_block_is_saved_with_the_wall_clock_time(wall_clock: FakeClock) -> None:
	store = FakeBlockedAddressStore()
	blocks = AddressBlocks(wall_clock, store, FakeLog())
	record = _block(blocks)
	expected = BlockedAddress(ADDRESS, blocked_at=1_796_292_000.0, last_attempt=1_796_292_000.0)
	assert record == expected
	assert store.saved == [expected]


def test_wrong_passwords_short_of_a_block_are_not_saved(wall_clock: FakeClock) -> None:
	store = FakeBlockedAddressStore()
	blocks = AddressBlocks(wall_clock, store, FakeLog())
	for _ in range(4):
		assert blocks.record_failure(ADDRESS) is None
	assert store.saves == 0


def test_a_correct_password_resets_the_count(wall_clock: FakeClock) -> None:
	blocks = AddressBlocks(wall_clock, FakeBlockedAddressStore(), FakeLog())
	for _ in range(4):
		blocks.record_failure(ADDRESS)
	blocks.record_success(ADDRESS)
	for _ in range(4):
		assert blocks.record_failure(ADDRESS) is None


def test_a_refused_attempt_is_saved_as_the_last(wall_clock: FakeClock) -> None:
	store = FakeBlockedAddressStore()
	blocks = AddressBlocks(wall_clock, store, FakeLog())
	_block(blocks)
	wall_clock.advance(60.0)
	assert blocks.refuse_if_blocked(ADDRESS) is True
	assert store.saved == [BlockedAddress(ADDRESS, blocked_at=1_796_292_000.0, last_attempt=1_796_292_060.0)]


def test_an_address_not_blocked_is_not_refused_and_nothing_is_saved(wall_clock: FakeClock) -> None:
	store = FakeBlockedAddressStore()
	blocks = AddressBlocks(wall_clock, store, FakeLog())
	assert blocks.refuse_if_blocked(ADDRESS) is False
	assert store.saves == 0


def test_unblock_is_saved(wall_clock: FakeClock) -> None:
	store = FakeBlockedAddressStore()
	blocks = AddressBlocks(wall_clock, store, FakeLog())
	_block(blocks)
	assert blocks.unblock(ADDRESS) is True
	assert store.saved == []
	assert blocks.refuse_if_blocked(ADDRESS) is False


def test_unblock_of_an_address_not_blocked_saves_nothing(wall_clock: FakeClock) -> None:
	store = FakeBlockedAddressStore()
	blocks = AddressBlocks(wall_clock, store, FakeLog())
	assert blocks.unblock(ADDRESS) is False
	assert store.saves == 0


def test_a_failed_write_is_logged_and_the_block_still_holds(wall_clock: FakeClock) -> None:
	log = FakeLog()
	blocks = AddressBlocks(wall_clock, FakeBlockedAddressStore(unwritable=True), log)
	assert _block(blocks) is not None
	assert blocks.refuse_if_blocked(ADDRESS) is True
	assert len(log.errors) == 2


def test_calls_from_two_threads_lose_no_block(wall_clock: FakeClock) -> None:
	store = FakeBlockedAddressStore()
	blocks = AddressBlocks(wall_clock, store, FakeLog())
	addresses = [f"10.0.{t}.{i}" for t in range(4) for i in range(25)]
	start = threading.Barrier(4)

	def block_some(chunk: list[str]) -> None:
		start.wait()
		for address in chunk:
			_block(blocks, address)
			blocks.blocked()

	threads = [threading.Thread(target=block_some, args=(addresses[t::4],)) for t in range(4)]
	for thread in threads:
		thread.start()
	for thread in threads:
		thread.join(timeout=10.0)
	assert {r.address for r in blocks.blocked()} == set(addresses)
	assert {r.address for r in store.saved} == set(addresses)
