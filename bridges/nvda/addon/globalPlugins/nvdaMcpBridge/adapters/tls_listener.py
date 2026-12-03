# nvdaMcpBridge adapters -- TlsListener: the Arrivals leaf over TCP and TLS 1.3.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing Arrivals: binds and accepts; each arrival completes the TLS handshake within
#       a deadline counted from its accept, or is closed untouched.
# BUILT BY: adapters/build_listener.py, and directly by test scaffolding that binds port 0.
# USED BY: adapters/authenticating_listener.py, through the Arrivals seam.

from __future__ import annotations

import select
import socket
import ssl
import time

from .ports.arrivals import Arrival, Arrivals
from .ports.listener import ListenerClosed
from .ports.tls_identity import TlsIdentityFiles
from .ports.transport import Transport
from .socket_transport import DEFAULT_POLL_TIMEOUT, SocketTransport

DEFAULT_ACCEPT_TIMEOUT: float = 0.5

DEFAULT_HANDSHAKE_TIMEOUT: float = 10.0


class TlsListener(Arrivals):
	def __init__(
		self,
		host: str,
		port: int,
		identity: TlsIdentityFiles,
		*,
		handshake_timeout: float = DEFAULT_HANDSHAKE_TIMEOUT,
		accept_timeout: float = DEFAULT_ACCEPT_TIMEOUT,
		recv_timeout: float = DEFAULT_POLL_TIMEOUT,
	) -> None:
		self._host = host
		self._port = port
		self._identity = identity
		self._handshake_timeout = handshake_timeout
		self._accept_timeout = accept_timeout
		self._recv_timeout = recv_timeout
		self._context: ssl.SSLContext | None = None
		self._sock: socket.socket | None = None
		self._endpoint = _endpoint(host, port)
		self._closed = False

	@property
	def endpoint(self) -> str:
		return self._endpoint

	def open(self) -> None:
		context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
		context.minimum_version = ssl.TLSVersion.TLSv1_3
		context.load_cert_chain(self._identity.cert_path, self._identity.key_path)
		family, _, _, _, address = socket.getaddrinfo(
			self._host, self._port, type=socket.SOCK_STREAM, flags=socket.AI_NUMERICHOST | socket.AI_PASSIVE
		)[0]
		sock = socket.socket(family, socket.SOCK_STREAM)
		try:
			# On Windows SO_REUSEADDR would let another process bind the same port and take connections.
			if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
				sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
			else:
				sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
			sock.bind(address)
			sock.listen(4)
			sock.settimeout(self._accept_timeout)
		except BaseException:
			sock.close()
			raise
		bound = sock.getsockname()
		self._endpoint = _endpoint(str(bound[0]), int(bound[1]))
		self._context = context
		self._sock = sock

	def accept(self) -> Arrival:
		if self._sock is None or self._context is None or self._closed:
			raise ListenerClosed
		try:
			conn, address = self._sock.accept()
		except TimeoutError:
			raise
		except OSError:
			if self._closed:
				raise ListenerClosed from None
			raise
		return _TlsArrival(
			conn,
			str(address[0]),
			self._context,
			time.monotonic() + self._handshake_timeout,
			self._recv_timeout,
		)

	def close(self) -> None:
		self._closed = True
		sock = self._sock
		self._sock = None
		if sock is not None:
			sock.close()


class _TlsArrival(Arrival):
	def __init__(
		self, conn: socket.socket, peer: str, context: ssl.SSLContext, deadline: float, recv_timeout: float
	) -> None:
		self._conn = conn
		self._peer = peer
		self._context = context
		self._deadline = deadline
		self._recv_timeout = recv_timeout

	@property
	def peer(self) -> str:
		return self._peer

	def handshake(self) -> Transport:
		try:
			tls = _handshake(self._context, self._conn, self._deadline)
		except (OSError, ValueError):
			self._conn.close()
			raise TimeoutError from None
		return SocketTransport(tls, peer=self._peer, poll_timeout=self._recv_timeout)

	def close(self) -> None:
		self._conn.close()


def _handshake(context: ssl.SSLContext, conn: socket.socket, deadline: float) -> ssl.SSLSocket:
	"""A per-call socket timeout would let a peer that trickles bytes hold the handshake open forever."""
	conn.setblocking(False)
	# The wrapped socket takes over the connection, so closing conn alone would leave it open.
	tls = context.wrap_socket(conn, server_side=True, do_handshake_on_connect=False)
	try:
		while True:
			try:
				tls.do_handshake()
				break
			except ssl.SSLWantReadError:
				readable, writable = [tls], []
			except ssl.SSLWantWriteError:
				readable, writable = [], [tls]
			remaining = deadline - time.monotonic()
			if remaining <= 0 or not any(select.select(readable, writable, [], remaining)):
				raise TimeoutError
		tls.setblocking(True)
	except BaseException:
		tls.close()
		raise
	return tls


def _endpoint(host: str, port: int) -> str:
	return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
