# nvdaMcpBridge adapters -- BridgeServer: the start/stop connection controller.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter-layer controller owning the accept thread and the session thread; one session at a time, and
#       every other caller closed at once and reported, rather than left waiting.
# BUILT BY: plugin.py.
# USED BY: plugin.py and the bridge control dialog.

from __future__ import annotations

import enum
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..domain.controllers.teardown_reason import TeardownReason
from ..domain.entities.bridge_events import BridgeEvent, BridgeEventType
from ..domain.entities.failed_attempt import FailedAttempt, FailedAttemptReport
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
		on_failed_attempt: FailedAttemptReport | None = None,
	) -> None:
		"""A None listener must be supplied to start()."""
		self._listener = listener
		self._session_factory = session_factory
		self._event_bus = event_bus
		self._clock = clock
		self._on_failed_attempt = on_failed_attempt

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

	def _notify(self, status: ServerStatus) -> None:
		"""Emits the status captured under the lock at the transition, never one re-read later."""
		bus = self._event_bus
		if bus is not None:
			bus.emit(BridgeEvent(type=BridgeEventType.SERVER_STATUS, payload=status))

	@property
	def status(self) -> ServerStatus:
		with self._lock:
			return self._snapshot()

	def _snapshot(self) -> ServerStatus:
		"""Call holding the lock."""
		return ServerStatus(self._state, self._endpoint, self._peer, self._since)

	def in_use(self) -> bool:
		with self._lock:
			return self._active_session is not None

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
			accept_thread = threading.Thread(
				target=self._accept_loop, args=(current,), name="nvdaMcpBridge-accept", daemon=True
			)
			self._accept_thread = accept_thread
			listening = self._snapshot()
		# Announced before the accept thread exists, so no session event can precede it.
		self._notify(listening)
		accept_thread.start()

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
			stopped = self._snapshot()
		self._notify(stopped)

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
					stopped = self._snapshot()
				if session is not None:
					session.request_teardown(TeardownReason.EXTERNAL)
				self._notify(stopped)

	def _admit(self, transport: Transport) -> None:
		if self.in_use():
			_close_quietly(transport)
			self._report_in_use(transport.peer)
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
			active = self._snapshot()
		self._notify(active)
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
				listening = self._snapshot()
			if released:
				self._notify(listening)

	def _report_in_use(self, peer: str) -> None:
		report = self._on_failed_attempt
		if report is None:
			return
		try:
			report(peer, FailedAttempt.IN_USE)
		except Exception:
			pass  # a reporting fault must not end the accept loop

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
