# nvdaMcpBridge adapters -- AuthenticatingListener: the password at the door of a TLS connection.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing Listener over the Arrivals seam; turns every arrival away while a session holds
#       the bridge, otherwise completes its handshake, reads and answers the authenticate line, and hands
#       over only a connection whose password was accepted, reporting every one it turns away.
# BUILT BY: adapters/build_listener.py, and test scaffolding.
# USED BY: adapters/bridge_server.py, through the Listener seam; runs on the accept thread.

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Final, NoReturn

from .. import protocol
from ..domain.entities.failed_attempt import FailedAttempt, FailedAttemptReport
from .ports.listener import Listener
from .ports.transport import Transport

if TYPE_CHECKING:
	from ..domain.controllers.address_blocks import AddressBlocks
	from ..domain.ports.bridge_config import BridgeConfig
	from ..domain.ports.clock import Clock
	from .ports.arrivals import Arrival, Arrivals
	from .ports.password_hasher import PasswordHasher

#: From the moment accept() is entered, so the TLS handshake and the authenticate line share it.
DEADLINE_SECONDS: Final = 10.0

#: A longer first line is not an authenticate line, and reading it would let a caller grow memory.
MAX_LINE_BYTES: Final = 64 * 1024

#: True while a session holds the bridge.
InUseQuery = Callable[[], bool]
#: Called with the address when a wrong password blocks it.
BlockReport = Callable[[str], None]

BLOCKED_MESSAGE: Final = (
	"This address is blocked after repeated wrong passwords; "
	"a person at the bridge's machine must unblock it."
)


class _Rejected(Exception):
	"""The connection was answered, or dropped, and must not be handed over."""

	def __init__(self, kind: FailedAttempt, *, blocked: bool = False) -> None:
		super().__init__(kind.value)
		self.kind = kind
		self.blocked = blocked


class AuthenticatingListener(Listener):
	def __init__(
		self,
		arrivals: Arrivals,
		clock: Clock,
		config: BridgeConfig,
		hasher: PasswordHasher,
		blocks: AddressBlocks,
		in_use: InUseQuery,
		on_failed_attempt: FailedAttemptReport,
		on_block: BlockReport,
		*,
		deadline: float = DEADLINE_SECONDS,
	) -> None:
		self._arrivals = arrivals
		self._clock = clock
		self._config = config
		self._hasher = hasher
		self._blocks = blocks
		self._in_use = in_use
		self._on_failed_attempt = on_failed_attempt
		self._on_block = on_block
		self._deadline = deadline
		self._closed = False

	@property
	def endpoint(self) -> str:
		return self._arrivals.endpoint

	def open(self) -> None:
		self._closed = False
		self._arrivals.open()

	def accept(self) -> Transport:
		"""TimeoutError for each connection not handed over, so the accept loop simply polls again."""
		deadline = self._clock.monotonic() + self._deadline
		arrival = self._arrivals.accept()
		address = arrival.peer
		try:
			transport = self._handshake(arrival)
		except _Rejected as rejected:
			self._report(address, rejected)
			raise TimeoutError from None
		try:
			return self._admit(transport, deadline)
		except _Rejected as rejected:
			_close_quietly(transport)
			if not self._closed:
				self._report(address, rejected)
			raise TimeoutError from None
		except BaseException:
			_close_quietly(transport)
			raise

	def close(self) -> None:
		self._closed = True
		self._arrivals.close()

	def _handshake(self, arrival: Arrival) -> Transport:
		if self._in_use():
			_close_quietly(arrival)
			raise _Rejected(FailedAttempt.IN_USE)
		try:
			return arrival.handshake()
		except TimeoutError:
			raise _Rejected(FailedAttempt.FAILED) from None
		except BaseException:
			_close_quietly(arrival)
			raise

	def _admit(self, transport: Transport, deadline: float) -> Transport:
		address = transport.peer
		# Read before any answer: closing a socket with unread data resets it, losing the answer.
		line, rest = self._read_line(transport, deadline)
		if self._blocks.refuse_if_blocked(address):
			self._refuse(
				transport,
				protocol.RefusalReason.LOCKED_OUT,
				BLOCKED_MESSAGE,
				_Rejected(FailedAttempt.LOCKED_OUT),
			)
		password = _password(line)
		if password is None:
			raise _Rejected(FailedAttempt.FAILED)
		stored = self._config.get_password_hash()
		accepted = stored is not None and self._hasher.verify(stored, password)
		del password
		if not accepted:
			self._refuse(
				transport,
				protocol.RefusalReason.WRONG_PASSWORD,
				"The password is wrong.",
				_Rejected(
					FailedAttempt.WRONG_PASSWORD, blocked=self._blocks.record_failure(address) is not None
				),
			)
		self._blocks.record_success(address)
		transport.sendall(
			protocol.encode_message(protocol.Authenticated(type=protocol.PreambleType.AUTHENTICATED.value))
		)
		return _ReplayTransport(transport, rest) if rest else transport

	def _report(self, address: str, rejected: _Rejected) -> None:
		# A fault in a report must not reach the accept loop, which stops on any exception from accept().
		try:
			self._on_failed_attempt(address, rejected.kind)
			if rejected.blocked:
				self._on_block(address)
		except Exception:
			pass

	def _read_line(self, transport: Transport, deadline: float) -> tuple[bytes, bytes]:
		buffer = bytearray()
		while True:
			newline = buffer.find(b"\n")
			if newline >= 0:
				return bytes(buffer[:newline]), bytes(buffer[newline + 1 :])
			if len(buffer) > MAX_LINE_BYTES or self._closed or self._clock.monotonic() >= deadline:
				raise _Rejected(FailedAttempt.FAILED)
			try:
				chunk = transport.recv()
			except TimeoutError:
				continue
			if not chunk:
				raise _Rejected(FailedAttempt.FAILED)
			buffer.extend(chunk)

	@staticmethod
	def _refuse(
		transport: Transport, reason: protocol.RefusalReason, message: str, rejected: _Rejected
	) -> NoReturn:
		refused = protocol.Refused(
			type=protocol.PreambleType.REFUSED.value, reason=reason.value, message=message
		)
		try:
			transport.sendall(protocol.encode_message(refused))
		except OSError:
			pass
		raise rejected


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


def _close_quietly(connection: Transport | Arrival) -> None:
	try:
		connection.close()
	except Exception:
		pass
