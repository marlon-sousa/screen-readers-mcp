# nvdaMcpBridge tests -- unit tests for the ConnectionMode entity.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import pytest
from nvdaMcpBridge.domain.entities.connection_mode import DEFAULT, ConnectionMode


class TestConnectionMode:
	def test_members(self) -> None:
		assert list(ConnectionMode) == [ConnectionMode.NAMED_PIPE, ConnectionMode.TLS]

	def test_default_is_named_pipe(self) -> None:
		assert DEFAULT is ConnectionMode.NAMED_PIPE

	def test_string_values(self) -> None:
		assert ConnectionMode.NAMED_PIPE.value == "namedPipe"
		assert ConnectionMode.TLS.value == "tls"

	def test_str_enum_members_are_strings(self) -> None:
		assert isinstance(ConnectionMode.NAMED_PIPE, str)
		assert ConnectionMode.NAMED_PIPE == "namedPipe"

	def test_from_string_round_trips(self) -> None:
		assert ConnectionMode("namedPipe") is ConnectionMode.NAMED_PIPE
		assert ConnectionMode("tls") is ConnectionMode.TLS

	@pytest.mark.parametrize("removed", ["loopbackTcp", "remoteTcp"])
	def test_unprotected_tcp_is_no_longer_a_mode(self, removed: str) -> None:
		with pytest.raises(ValueError):
			ConnectionMode(removed)
