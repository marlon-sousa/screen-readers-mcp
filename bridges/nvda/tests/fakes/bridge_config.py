# nvdaMcpBridge tests -- FakeBridgeConfig, standing in for the BridgeConfig port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from datetime import date

from nvdaMcpBridge.domain.entities.connection_mode import DEFAULT, ConnectionMode
from nvdaMcpBridge.domain.entities.silence_cap import DEFAULT_LIFT_AFTER, DEFAULT_WARN_AFTER
from nvdaMcpBridge.domain.ports.bridge_config import DEFAULT_QUICK_REPLIES, BridgeConfig


class FakeBridgeConfig(BridgeConfig):
	def __init__(
		self,
		*,
		mode: ConnectionMode = DEFAULT,
		auto_start: bool = False,
		check_updates: bool = True,
		auto_accept: bool = False,
		unattended: bool = False,
		warn_seconds: float = DEFAULT_WARN_AFTER,
		lift_seconds: float = DEFAULT_LIFT_AFTER,
		tls_address: str | None = None,
		tls_port: int | None = None,
		password_hash: str | None = None,
		tls_accepted_on: date | None = None,
	) -> None:
		self._mode = mode
		self._auto_start = auto_start
		self._check_updates = check_updates
		self._auto_accept = auto_accept
		self._unattended = unattended
		self._warn_seconds = warn_seconds
		self._lift_seconds = lift_seconds
		self._tls_address = tls_address
		self._tls_port = tls_port
		self._password_hash = password_hash
		self._tls_accepted_on = tls_accepted_on
		self._quick_replies = list(DEFAULT_QUICK_REPLIES)

	def get_connection_mode(self) -> ConnectionMode:
		return self._mode

	def set_connection_mode(self, mode: ConnectionMode) -> None:
		self._mode = mode

	def get_auto_start(self) -> bool:
		return self._auto_start

	def set_auto_start(self, value: bool) -> None:
		self._auto_start = value

	def get_check_updates(self) -> bool:
		return self._check_updates

	def set_check_updates(self, value: bool) -> None:
		self._check_updates = value

	def get_auto_accept(self) -> bool:
		return self._auto_accept

	def set_auto_accept(self, value: bool) -> None:
		self._auto_accept = value

	def get_unattended(self) -> bool:
		return self._unattended

	def set_unattended(self, value: bool) -> None:
		self._unattended = value

	def get_silence_warn_seconds(self) -> float:
		return self._warn_seconds

	def set_silence_warn_seconds(self, value: float) -> None:
		self._warn_seconds = value

	def get_silence_lift_seconds(self) -> float:
		return self._lift_seconds

	def set_silence_lift_seconds(self, value: float) -> None:
		self._lift_seconds = value

	def get_tls_address(self) -> str | None:
		return self._tls_address

	def set_tls_address(self, value: str) -> None:
		self._tls_address = value

	def get_tls_port(self) -> int | None:
		return self._tls_port

	def set_tls_port(self, value: int) -> None:
		self._tls_port = value

	def get_password_hash(self) -> str | None:
		return self._password_hash

	def set_password_hash(self, value: str) -> None:
		self._password_hash = value

	def get_tls_accepted_on(self) -> date | None:
		return self._tls_accepted_on

	def set_tls_accepted_on(self, day: date) -> None:
		self._tls_accepted_on = day

	def get_quick_replies(self) -> list[str]:
		return list(self._quick_replies)

	def set_quick_replies(self, replies: list[str]) -> None:
		self._quick_replies = [reply.strip() for reply in replies if reply.strip()]
