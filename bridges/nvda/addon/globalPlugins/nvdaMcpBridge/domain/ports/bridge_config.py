# nvdaMcpBridge domain -- the BridgeConfig port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: domain port, the persisted bridge preferences.
# IMPLEMENTED BY: adapters/ini_bridge_config.py; tests/fakes/bridge_config.py.
# USED BY: plugin.py, views/bridge_dialog.py and views/quick_replies_dialog.py.

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
	from datetime import date

	from ..entities.connection_mode import ConnectionMode

#: In English; plugin.py hands its adapter the translated list, which is what a person sees.
DEFAULT_QUICK_REPLIES: Final[tuple[str, ...]] = (
	"Yes",
	"No",
	"Done",
	"Wait, I'm checking something",
	"Stop what you're doing",
)


class BridgeConfig(ABC):
	"""Profile-independent: these are machine-wide and must survive an NVDA profile switch."""

	@abstractmethod
	def get_connection_mode(self) -> ConnectionMode:
		"""DEFAULT when no file exists yet."""

	@abstractmethod
	def set_connection_mode(self, mode: ConnectionMode) -> None:
		"""Creates the directory and file on first save."""

	@abstractmethod
	def get_auto_start(self) -> bool:
		"""Default ``False``."""

	@abstractmethod
	def set_auto_start(self, value: bool) -> None:
		"""Creates the directory and file on first save."""

	@abstractmethod
	def get_check_updates(self) -> bool:
		"""Whether starting the bridge asks the project site for a newer version. Default ``True``."""

	@abstractmethod
	def set_check_updates(self, value: bool) -> None:
		"""Creates the directory and file on first save."""

	@abstractmethod
	def get_auto_accept(self) -> bool:
		"""Whether a session starts without asking the person first. Default ``False``.

		The bridge asks only when this and unattended are both off; neither overwrites the other.
		"""

	@abstractmethod
	def set_auto_accept(self, value: bool) -> None:
		"""Creates the directory and file on first save."""

	@abstractmethod
	def get_unattended(self) -> bool:
		"""Whether nobody is sitting at this machine, which disables the silence cap. Default ``False``.

		A machine setting, never the persona or the wire: an agent must not be able to set its own ceiling.
		"""

	@abstractmethod
	def set_unattended(self, value: bool) -> None:
		"""Creates the directory and file on first save."""

	@abstractmethod
	def get_silence_warn_seconds(self) -> float:
		"""Default 45."""

	@abstractmethod
	def set_silence_warn_seconds(self, value: float) -> None:
		"""Persist the warning threshold."""

	@abstractmethod
	def get_silence_lift_seconds(self) -> float:
		"""Default 90."""

	@abstractmethod
	def set_silence_lift_seconds(self, value: float) -> None:
		"""Persist the lift threshold."""

	@abstractmethod
	def get_tls_address(self) -> str | None:
		"""None when absent: where the bridge listens on a network has no default."""

	@abstractmethod
	def set_tls_address(self, value: str) -> None:
		"""Only a value TlsSettings accepts is ever stored."""

	@abstractmethod
	def get_tls_port(self) -> int | None:
		"""None when absent or not a whole number."""

	@abstractmethod
	def set_tls_port(self, value: int) -> None:
		"""Only a value TlsSettings accepts is ever stored."""

	@abstractmethod
	def get_password_hash(self) -> str | None:
		"""The PHC string; None when no password has been set."""

	@abstractmethod
	def set_password_hash(self, value: str) -> None:
		"""Never the password itself."""

	@abstractmethod
	def get_tls_accepted_on(self) -> date | None:
		"""The day the network warning was accepted for good; None asks again before every start."""

	@abstractmethod
	def set_tls_accepted_on(self, day: date) -> None: ...

	@abstractmethod
	def get_quick_replies(self) -> list[str]:
		"""The defaults when none were ever stored; an empty list when the person removed them all."""

	@abstractmethod
	def set_quick_replies(self, replies: list[str]) -> None:
		"""Blank entries are dropped and surrounding whitespace trimmed."""
