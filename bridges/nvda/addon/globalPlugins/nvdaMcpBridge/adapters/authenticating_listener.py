# nvdaMcpBridge adapters -- AuthenticatingListener: the password at the door of a TLS connection.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing Listener over an inner Listener; reads the authenticate line, answers it, and
#       hands over only a connection whose password was accepted while no session held the bridge.
# BUILT BY: adapters/build_listener.py, and test scaffolding.
# USED BY: adapters/bridge_server.py, through the Listener seam; runs on the accept thread.

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Final, NoReturn

from .. import protocol
from .ports.listener import Listener
from .ports.transport import Transport

if TYPE_CHECKING:
	from ..domain.entities.auth_lockout import AuthLockout
	from ..domain.ports.bridge_config import BridgeConfig
	from ..domain.ports.clock import Clock
	from .ports.password_hasher import PasswordHasher

#: From the moment accept() is entered, so the TLS handshake and the authenticate line share it.
DEADLINE_SECONDS: Final = 10.0

#: A longer first line is not an authenticate line, and reading it would let a caller grow memory.
MAX_LINE_BYTES: Final = 64 * 1024

BusyQuery = Callable[[], "str | None"]
LockoutNotice = Callable[[str], None]


class _Rejected(Exception):
	"""The connection was answered, or dropped, and must not be handed over."""


class AuthenticatingListener(Listener):
	def __init__(
		self,
		inner: Listener,
		clock: Clock,
		config: BridgeConfig,
		hasher: PasswordHasher,
		lockout: AuthLockout,
		on_lockout: LockoutNotice,
		busy: BusyQuery,
		*,
		deadline: float = DEADLINE_SECONDS,
	) -> None:
		"""``busy`` names who holds the bridge, or returns None when nobody does."""
		self._inner = inner
		self._clock = clock
		self._config = config
		self._hasher = hasher
		self._lockout = lockout
		self._on_lockout = on_lockout
		self._busy = busy
		self._deadline = deadline
		self._closed = False

	@property
	def endpoint(self) -> str:
		return self._inner.endpoint

	def open(self) -> None:
		self._closed = False
		self._inner.open()

	def accept(self) -> Transport:
		"""TimeoutError for each connection not handed over, so the accept loop simply polls again."""
		deadline = self._clock.monotonic() + self._deadline
		transport = self._inner.accept()
		try:
			return self._admit(transport, deadline)
		except _Rejected:
			_close_quietly(transport)
			raise TimeoutError from None
		except BaseException:
			_close_quietly(transport)
			raise

	def close(self) -> None:
		self._closed = True
		self._inner.close()

	def _admit(self, transport: Transport, deadline: float) -> Transport:
		address = transport.peer
		# Read before any answer: closing a socket with unread data resets it, losing the answer.
		line, rest = self._read_line(transport, deadline)
		retry_after = self._lockout.retry_after(address)
		if retry_after is not None:
			self._refuse(transport, protocol.RefusalReason.LOCKED_OUT, _locked_out_message(retry_after))
		password = _password(line)
		if password is None:
			self._fail(address)
			raise _Rejected
		stored = self._config.get_password_hash()
		accepted = stored is not None and self._hasher.verify(stored, password)
		del password
		if not accepted:
			self._fail(address)
			self._refuse(transport, protocol.RefusalReason.WRONG_PASSWORD, "The password is wrong.")
		self._lockout.record_success(address)
		holder = self._busy()
		if holder is not None:
			self._refuse(transport, protocol.RefusalReason.BUSY, holder)
		transport.sendall(
			protocol.encode_message(protocol.Authenticated(type=protocol.PreambleType.AUTHENTICATED.value))
		)
		return _ReplayTransport(transport, rest) if rest else transport

	def _fail(self, address: str) -> None:
		if self._lockout.record_failure(address) is not None:
			self._on_lockout(address)

	def _read_line(self, transport: Transport, deadline: float) -> tuple[bytes, bytes]:
		buffer = bytearray()
		while True:
			newline = buffer.find(b"\n")
			if newline >= 0:
				return bytes(buffer[:newline]), bytes(buffer[newline + 1 :])
			if len(buffer) > MAX_LINE_BYTES or self._closed or self._clock.monotonic() >= deadline:
				raise _Rejected
			try:
				chunk = transport.recv()
			except TimeoutError:
				continue
			if not chunk:
				raise _Rejected
			buffer.extend(chunk)

	@staticmethod
	def _refuse(transport: Transport, reason: protocol.RefusalReason, message: str) -> NoReturn:
		refused = protocol.Refused(
			type=protocol.PreambleType.REFUSED.value, reason=reason.value, message=message
		)
		try:
			transport.sendall(protocol.encode_message(refused))
		except OSError:
			pass
		raise _Rejected


class _ReplayTransport(Transport):
	"""Serves bytes that arrived behind the authenticate line before reading the connection again."""

	def __init__(self, inner: Transport, pending: bytes) -> None:
		self._inner = inner
		self._pending = pending

	@property
	def peer(self) -> str:
		return self._inner.peer

	def recv(self) -> bytes:
		if self._pending:
			chunk, self._pending = self._pending, b""
			return chunk
		return self._inner.recv()

	def sendall(self, data: bytes) -> None:
		self._inner.sendall(data)

	def close(self) -> None:
		self._inner.close()


def _password(line: bytes) -> str | None:
	"""None for anything that is not a well-formed authenticate line."""
	try:
		request = protocol.from_dict(protocol.AuthenticateRequest, protocol.decode_message(line))
	except Exception:
		return None
	return request.password


def _locked_out_message(retry_after: float) -> str:
	seconds = max(1, math.ceil(retry_after))
	return f"Too many wrong passwords from this address; try again in {seconds} seconds."


def _close_quietly(transport: Transport) -> None:
	try:
		transport.close()
	except Exception:
		pass
