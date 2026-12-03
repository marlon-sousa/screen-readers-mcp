# nvdaMcpBridge adapters -- TlsListener: the Listener leaf over TCP and TLS 1.3.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing Listener: binds, accepts, and completes the TLS handshake within a deadline.
# BUILT BY: adapters/build_listener.py, and directly by test scaffolding that binds port 0.
# USED BY: adapters/authenticating_listener.py, through the Listener seam.

from __future__ import annotations

import select
import socket
import ssl
import time

from .ports.listener import Listener, ListenerClosed
from .ports.tls_identity import TlsIdentityFiles
from .ports.transport import Transport
from .socket_transport import DEFAULT_POLL_TIMEOUT, SocketTransport

DEFAULT_ACCEPT_TIMEOUT: float = 0.5

DEFAULT_HANDSHAKE_TIMEOUT: float = 10.0


class TlsListener(Listener):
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

	def accept(self) -> Transport:
		"""A connection whose handshake fails or overruns is closed and reported as TimeoutError."""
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
		try:
			tls = self._handshake(self._context, conn, time.monotonic() + self._handshake_timeout)
		except (OSError, ValueError):
			conn.close()
			raise TimeoutError from None
		return SocketTransport(tls, peer=str(address[0]), poll_timeout=self._recv_timeout)

	def close(self) -> None:
		self._closed = True
		sock = self._sock
		self._sock = None
		if sock is not None:
			sock.close()

	@staticmethod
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
