# nvdaMcpBridge adapters -- BridgeServer: the start/stop connection controller.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter-layer controller owning the accept thread and the session thread; one session at a time, and
#       every other caller refused busy rather than left waiting.
# BUILT BY: plugin.py.
# USED BY: plugin.py and the bridge control dialog.

from __future__ import annotations

import datetime
import enum
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from .. import protocol
from ..domain.controllers.teardown_reason import TeardownReason
from ..domain.entities.bridge_events import BridgeEvent, BridgeEventType
from ..domain.ports.event_bus import EventBus
from .ports.listener import Listener, ListenerClosed

if TYPE_CHECKING:
	from ..domain.controllers.commands.session_context import SessionContext
	from ..domain.controllers.session import Session
	from ..domain.ports.clock import Clock
	from .ports.transport import Transport

SessionFactory = Callable[["Transport"], "Session"]

#: stop() is often called on NVDA's main thread, so its join must stay short enough that speech never stalls.
_STOP_JOIN_TIMEOUT: float = 5.0

#: How long a refused local caller has to send the hello it is refused in place of.
REFUSAL_READ_SECONDS: Final = 10.0

#: How long a refused caller has to read the refusal and hang up before the bridge closes on it.
REFUSAL_LINGER_SECONDS: Final = 2.0


class ServerState(enum.Enum):
	STOPPED = "stopped"
	LISTENING = "listening"
	SESSION_ACTIVE = "session-active"


@dataclass(frozen=True)
class ServerStatus:
	"""``endpoint`` is None when stopped; ``peer`` and ``since`` (epoch seconds) are None with no session."""

	state: ServerState
	endpoint: str | None
	peer: str | None = None
	since: float | None = None


class BridgeServer:
	def __init__(
		self,
		listener: Listener | None,
		session_factory: SessionFactory,
		event_bus: EventBus | None = None,
		*,
		clock: Clock,
	) -> None:
		"""A None listener must be supplied to start()."""
		self._listener = listener
		self._session_factory = session_factory
		self._event_bus = event_bus
		self._clock = clock

		# One lock guards every field shared between the accept thread, the session thread and a caller.
		self._lock = threading.Lock()
		self._state = ServerState.STOPPED
		self._endpoint: str | None = None
		self._peer: str | None = None
		self._since: float | None = None
		self._active_session: Session | None = None
		self._accept_thread: threading.Thread | None = None
		self._session_thread: threading.Thread | None = None
		self._stopping = False

	def _notify(self) -> None:
		bus = self._event_bus
		if bus is not None:
			bus.emit(BridgeEvent(type=BridgeEventType.SERVER_STATUS, payload=self.status))

	@property
	def status(self) -> ServerStatus:
		with self._lock:
			return ServerStatus(self._state, self._endpoint, self._peer, self._since)

	def busy_message(self) -> str | None:
		"""Who holds the bridge and since when, or None when no session does."""
		with self._lock:
			if self._active_session is None:
				return None
			peer, since = self._peer, self._since
		started = datetime.datetime.fromtimestamp(since or 0.0, datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
		return f"This bridge is in use by a session from {peer}, since {started}."

	def start(self, listener: Listener | None = None) -> None:
		"""Binds on the caller's thread so a bind failure surfaces here, not in the accept thread."""
		with self._lock:
			if self._state is not ServerState.STOPPED:
				return
			if listener is not None:
				if self._listener is not None:
					self._listener.close()
				self._listener = listener
			if self._listener is None:
				raise RuntimeError("no listener to start")
			current = self._listener
			current.open()
			self._endpoint = current.endpoint
			self._state = ServerState.LISTENING
			self._stopping = False
			self._accept_thread = threading.Thread(
				target=self._accept_loop, args=(current,), name="nvdaMcpBridge-accept", daemon=True
			)
			self._accept_thread.start()
		self._notify()

	def stop(self) -> None:
		"""Never call on a server thread; the joins share one bound, since NVDA's main thread often calls."""
		with self._lock:
			accept_thread = self._accept_thread
			session_thread = self._session_thread
			session = self._active_session
			listener = self._listener
			self._stopping = True
		if session is not None:
			session.request_teardown(TeardownReason.EXTERNAL)
		if listener is not None:
			listener.close()
		deadline = self._clock.monotonic() + _STOP_JOIN_TIMEOUT
		for thread in (accept_thread, session_thread):
			if thread is not None and thread is not threading.current_thread():
				thread.join(timeout=max(0.0, deadline - self._clock.monotonic()))
		with self._lock:
			self._state = ServerState.STOPPED
			self._endpoint = None
			self._peer = None
			self._since = None
			self._active_session = None
			self._accept_thread = None
			self._session_thread = None
			self._stopping = False
		self._notify()

	def _accept_loop(self, listener: Listener) -> None:
		try:
			while not self._is_stopping():
				try:
					transport = listener.accept()
				except TimeoutError:
					continue
				except ListenerClosed:
					break
				except Exception:
					break  # an unexpected listener fault: stop, do not spin
				try:
					self._admit(transport)
				except Exception:
					# A single connection must never take the server down.
					_close_quietly(transport)
		finally:
			# stop() owns the status and the listener; this covers an abnormal exit only.
			if not self._is_stopping():
				listener.close()
				with self._lock:
					session = self._active_session
					self._state = ServerState.STOPPED
					self._endpoint = None
					self._peer = None
					self._since = None
				if session is not None:
					session.request_teardown(TeardownReason.EXTERNAL)
				self._notify()

	def _admit(self, transport: Transport) -> None:
		holder = self.busy_message()
		if holder is not None:
			threading.Thread(
				target=self._refuse_busy, args=(transport, holder), name="nvdaMcpBridge-refusal", daemon=True
			).start()
			return
		session = self._session_factory(transport)
		thread = threading.Thread(
			target=self._run_session, args=(session,), name="nvdaMcpBridge-session", daemon=True
		)
		with self._lock:
			self._active_session = session
			self._session_thread = thread
			self._state = ServerState.SESSION_ACTIVE
			self._peer = transport.peer
			self._since = self._clock.time()
			stopping = self._stopping
		self._notify()
		# stop() may have raced in before the session was registered, so tear it down here.
		if stopping:
			session.request_teardown(TeardownReason.EXTERNAL)
		thread.start()

	def _run_session(self, session: Session) -> None:
		try:
			session.run()
		except Exception:
			pass  # a session fault ends that session only
		finally:
			with self._lock:
				if self._active_session is session:
					self._active_session = None
				released = self._state is ServerState.SESSION_ACTIVE and not self._stopping
				if released:
					self._state = ServerState.LISTENING
					self._peer = None
					self._since = None
			if released:
				self._notify()

	def _refuse_busy(self, transport: Transport, holder: str) -> None:
		"""Reads the caller's hello first and lingers after answering, or a named pipe discards the answer."""
		try:
			self._read_until(transport, self._clock.monotonic() + REFUSAL_READ_SECONDS, first_line=True)
			refused = protocol.Refused(
				type=protocol.PreambleType.REFUSED.value,
				reason=protocol.RefusalReason.BUSY.value,
				message=holder,
			)
			transport.sendall(protocol.encode_message(refused))
			self._read_until(transport, self._clock.monotonic() + REFUSAL_LINGER_SECONDS, first_line=False)
		except Exception:
			pass
		finally:
			_close_quietly(transport)

	def _read_until(self, transport: Transport, deadline: float, *, first_line: bool) -> None:
		"""Returns at the first newline when ``first_line``, otherwise at EOF; either way by the deadline."""
		while self._clock.monotonic() < deadline:
			try:
				chunk = transport.recv()
			except TimeoutError:
				continue
			if not chunk or (first_line and b"\n" in chunk):
				return

	def current_session_context(self) -> SessionContext | None:
		"""Read under the lock because the caller is NVDA's main thread."""
		with self._lock:
			session = self._active_session
		if session is None:
			return None
		return session.session_context

	def _is_stopping(self) -> bool:
		with self._lock:
			return self._stopping


def _close_quietly(transport: Transport) -> None:
	try:
		transport.close()
	except Exception:
		pass
