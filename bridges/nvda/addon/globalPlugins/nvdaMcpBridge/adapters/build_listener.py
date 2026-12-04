# nvdaMcpBridge adapters -- build_listener: the single mode→Listener factory.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: a factory function mapping a ConnectionMode to its Listener stack; refuses TLS until it is ready.
# USED BY: plugin.py, for auto-start and for the dialog's Start button.

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .. import protocol
from ..domain.entities.connection_mode import ConnectionMode
from ..domain.entities.tls_settings import TlsSettings
from .authenticating_listener import AuthenticatingListener, BlockReport, InUseQuery
from .tls_listener import TlsListener

if TYPE_CHECKING:
	from ..domain.controllers.address_blocks import AddressBlocks
	from ..domain.entities.failed_attempt import FailedAttemptReport
	from ..domain.ports.bridge_config import BridgeConfig
	from ..domain.ports.clock import Clock
	from .ports.listener import Listener
	from .ports.local_addresses import LocalAddresses
	from .ports.password_hasher import PasswordHasher
	from .ports.tls_identity import TlsIdentity


class ListenerRefused(Exception):
	"""The message names everything still missing, in English, for NVDA's log."""


@dataclass(frozen=True)
class TlsCollaborators:
	"""What only TLS mode needs; the blocks are shared so they outlive any one listener."""

	hasher: PasswordHasher
	identity: TlsIdentity
	local_addresses: LocalAddresses
	clock: Clock
	blocks: AddressBlocks
	in_use: InUseQuery
	on_failed_attempt: FailedAttemptReport
	on_block: BlockReport


def tls_settings(config: BridgeConfig, tls: TlsCollaborators) -> TlsSettings:
	port = config.get_tls_port()
	return TlsSettings(
		address=config.get_tls_address(),
		port=None if port is None else str(port),
		password_hash=config.get_password_hash(),
		can_verify=tls.hasher.available(),
		local_addresses=tls.local_addresses.addresses(),
	)


def build_listener(mode: ConnectionMode, config: BridgeConfig, tls: TlsCollaborators) -> Listener:
	if mode is ConnectionMode.NAMED_PIPE:
		# Imported here: the named-pipe leaf calls ctypes.WinDLL when imported, and TLS must build anywhere.
		from .named_pipe_listener import NamedPipeListener

		return NamedPipeListener(protocol.DEFAULT_PIPE_NAME)
	if mode is ConnectionMode.TLS:
		settings = tls_settings(config, tls)
		address, port = settings.bind_address, settings.bind_port
		if not settings.ready or address is None or port is None:
			raise ListenerRefused(f"TLS mode cannot start. {settings.describe()}")
		inner = TlsListener(address, port, tls.identity.load_or_create())
		return AuthenticatingListener(
			inner,
			tls.clock,
			config,
			tls.hasher,
			tls.blocks,
			tls.in_use,
			tls.on_failed_attempt,
			tls.on_block,
		)
	raise ValueError(f"Unsupported connection mode: {mode}")
