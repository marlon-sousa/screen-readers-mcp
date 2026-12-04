# nvdaMcpBridge adapters -- JsonBlockedAddressStore: the blocked addresses as a JSON file.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing BlockedAddressStore over the ConfigFile seam, as blocked-addresses.json.
# BUILT BY: plugin.py, over a TextConfigFile beside config.ini.
# USED BY: domain/controllers/address_blocks.py, through the BlockedAddressStore port.

from __future__ import annotations

import json
from typing import cast

from ..domain.entities.blocked_address import BlockedAddress
from ..domain.ports.blocked_address_store import BlockedAddressStore
from .ports.config_file import ConfigFile


class JsonBlockedAddressStore(BlockedAddressStore):
	def __init__(self, file: ConfigFile) -> None:
		self._file = file

	def load(self) -> list[BlockedAddress]:
		"""ValueError when the file is not a list of records of this shape."""
		content = self._file.read()
		if content is None:
			return []
		data: object = json.loads(content)
		if not isinstance(data, list):
			raise ValueError("blocked-addresses.json is not a list")
		return [_record(item) for item in cast("list[object]", data)]

	def save(self, blocked: list[BlockedAddress]) -> None:
		records = [
			{"address": r.address, "blockedAt": r.blocked_at, "lastAttempt": r.last_attempt} for r in blocked
		]
		self._file.write(json.dumps(records, indent=2) + "\n")


def _record(item: object) -> BlockedAddress:
	if not isinstance(item, dict):
		raise ValueError("a blocked address is not an object")
	fields = cast("dict[str, object]", item)
	address = fields.get("address")
	if not isinstance(address, str) or not address:
		raise ValueError("a blocked address has no address")
	return BlockedAddress(
		address,
		blocked_at=_seconds(fields.get("blockedAt"), address),
		last_attempt=_seconds(fields.get("lastAttempt"), address),
	)


def _seconds(value: object, address: str) -> float:
	if isinstance(value, bool) or not isinstance(value, (int, float)):
		raise ValueError(f"the times of {address} are not numbers")
	return float(value)
