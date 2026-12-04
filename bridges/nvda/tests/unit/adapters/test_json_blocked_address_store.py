# Unit tests for adapters/json_blocked_address_store.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import json

import pytest
from fakes.config_file import FakeConfigFile
from nvdaMcpBridge.adapters.json_blocked_address_store import JsonBlockedAddressStore
from nvdaMcpBridge.domain.entities.blocked_address import BlockedAddress

RECORD = BlockedAddress("192.168.1.20", blocked_at=1_796_292_000.0, last_attempt=1_796_292_060.5)


def test_a_missing_file_is_an_empty_list() -> None:
	assert JsonBlockedAddressStore(FakeConfigFile()).load() == []


def test_what_is_saved_loads_back() -> None:
	file = FakeConfigFile()
	store = JsonBlockedAddressStore(file)
	store.save([RECORD, BlockedAddress("::1", blocked_at=1.0, last_attempt=1.0)])
	assert JsonBlockedAddressStore(file).load() == [RECORD, BlockedAddress("::1", 1.0, 1.0)]


def test_the_file_names_its_fields() -> None:
	file = FakeConfigFile()
	JsonBlockedAddressStore(file).save([RECORD])
	content = file.read()
	assert content is not None
	assert json.loads(content) == [
		{"address": "192.168.1.20", "blockedAt": 1_796_292_000.0, "lastAttempt": 1_796_292_060.5}
	]


def test_integer_times_are_read() -> None:
	file = FakeConfigFile('[{"address": "10.0.0.1", "blockedAt": 5, "lastAttempt": 6}]')
	assert JsonBlockedAddressStore(file).load() == [BlockedAddress("10.0.0.1", 5.0, 6.0)]


@pytest.mark.parametrize(
	"content",
	[
		"not json",
		'{"address": "10.0.0.1"}',
		"[7]",
		'[{"blockedAt": 1, "lastAttempt": 1}]',
		'[{"address": "", "blockedAt": 1, "lastAttempt": 1}]',
		'[{"address": "10.0.0.1", "blockedAt": "yesterday", "lastAttempt": 1}]',
		'[{"address": "10.0.0.1", "blockedAt": true, "lastAttempt": 1}]',
		'[{"address": "10.0.0.1", "blockedAt": 1}]',
	],
)
def test_a_damaged_file_raises(content: str) -> None:
	with pytest.raises(ValueError):
		JsonBlockedAddressStore(FakeConfigFile(content)).load()
