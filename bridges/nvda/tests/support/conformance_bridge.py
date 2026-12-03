# nvdaMcpBridge tests -- a real bridge, started from outside pytest.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: test scaffolding; a real headless bridge with a fake NVDA, startable as a process.
# USED BY: server/tests/conformance/, which launches this script and drives it with the real MCP server.
#
# The driver starts it with --transport, reads one JSON line naming the endpoint from stdout, and closes
# stdin to stop it; nothing else is ever written to stdout. Over tls that line also carries the throwaway
# identity's pin and password.

from __future__ import annotations

import argparse
import importlib.util
import json
import secrets
import socket
import sys
import tempfile
import uuid
from collections.abc import Sequence
from pathlib import Path

_SUPPORT_DIR = Path(__file__).resolve().parent
_TESTS_DIR = _SUPPORT_DIR.parent
_BRIDGE_ROOT = _TESTS_DIR.parent
_GLOBAL_PLUGINS = _BRIDGE_ROOT / "addon" / "globalPlugins"


def _bootstrap() -> None:
	"""Self-contained, because the driver is a Go test with no conftest to run first."""
	spec = importlib.util.spec_from_file_location("_sync_shared", _BRIDGE_ROOT / "sync_shared.py")
	assert spec is not None and spec.loader is not None
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	module.sync()
	for path in (_GLOBAL_PLUGINS, _TESTS_DIR):
		if str(path) not in sys.path:
			sys.path.insert(0, str(path))


_bootstrap()

from fakes.adapter_factory import FakeAdapterFactory  # noqa: E402
from fakes.announcer import FakeAnnouncer  # noqa: E402
from fakes.blocked_address_store import FakeBlockedAddressStore  # noqa: E402
from fakes.bridge_config import FakeBridgeConfig  # noqa: E402
from fakes.gesture_resolver import FakeGestureResolver  # noqa: E402
from fakes.log import FakeLog  # noqa: E402
from fakes.log_capture import FakeLogCapture  # noqa: E402
from fakes.session_signals import FakeSessionSignals  # noqa: E402
from fakes.user_prompter import FakeUserPrompter  # noqa: E402
from nvdaMcpBridge.adapters.authenticating_listener import AuthenticatingListener, InUseQuery  # noqa: E402
from nvdaMcpBridge.adapters.bridge_server import BridgeServer, SessionFactory  # noqa: E402
from nvdaMcpBridge.adapters.ports.listener import Listener, ListenerClosed  # noqa: E402
from nvdaMcpBridge.adapters.ports.transport import Transport  # noqa: E402
from nvdaMcpBridge.adapters.real_clock import RealClock  # noqa: E402
from nvdaMcpBridge.adapters.socket_transport import SocketTransport  # noqa: E402
from nvdaMcpBridge.domain.controllers.address_blocks import AddressBlocks  # noqa: E402
from nvdaMcpBridge.domain.controllers.session import Session  # noqa: E402
from nvdaMcpBridge.domain.entities.key_pin import KeyPin  # noqa: E402
from nvdaMcpBridge.domain.entities.silence_cap import SilenceCapPolicy  # noqa: E402
from nvdaMcpBridge.wiring import build_session  # noqa: E402

#: Attended but uncapped: the one pair a server that derived attendance from enabled would get wrong.
CONFORMANCE_CAP = SilenceCapPolicy(enabled=False)

#: Deliberately not a real NVDA version, so matching it against a live NVDA cannot pass by accident.
READER_VERSION = "2026.1.0-conformance"

SCRIPTED_SPEECH: dict[str, list[str]] = {
	"kb:NVDA+f7": ["Elements list dialog", "Links radio button checked"],
}

INITIAL_BRAILLE = ["elements lst dlg"]


class _PlainTcpListener(Listener):
	"""Unprotected TCP, which the bridge no longer offers; kept only until the server's conformance run moves
	to tls, and deleted with it."""

	def __init__(self) -> None:
		self._sock: socket.socket | None = None
		self._endpoint = "127.0.0.1:0"

	@property
	def endpoint(self) -> str:
		return self._endpoint

	def open(self) -> None:
		sock = socket.create_server(("127.0.0.1", 0))
		sock.settimeout(0.5)
		host, port = sock.getsockname()[:2]
		self._endpoint = f"{host}:{port}"
		self._sock = sock

	def accept(self) -> Transport:
		if self._sock is None:
			raise ListenerClosed
		try:
			conn, address = self._sock.accept()
		except TimeoutError:
			raise
		except OSError:
			raise ListenerClosed from None
		return SocketTransport(conn, peer=str(address[0]))

	def close(self) -> None:
		sock, self._sock = self._sock, None
		if sock is not None:
			sock.close()


class _Tls:
	"""A throwaway identity and password, printed for the driver; never the dialog's validation."""

	def __init__(self, directory: Path) -> None:
		# Imported here: cryptography is needed for tls only, so pipe runs on an interpreter without it.
		from nvdaMcpBridge.adapters.argon2_password_hasher import Argon2PasswordHasher
		from nvdaMcpBridge.adapters.file_tls_identity import FileTlsIdentity

		self.hasher = Argon2PasswordHasher()
		self.files = FileTlsIdentity(str(directory)).load_or_create()
		self.pin = KeyPin.from_spki_der(self.files.spki_der)
		self.password = secrets.token_urlsafe(18)

	def listener(self, in_use: InUseQuery) -> Listener:
		from nvdaMcpBridge.adapters.tls_listener import TlsListener

		clock = RealClock()
		config = FakeBridgeConfig(password_hash=self.hasher.hash(self.password))
		return AuthenticatingListener(
			TlsListener("127.0.0.1", 0, self.files),
			clock,
			config,
			self.hasher,
			AddressBlocks(clock, FakeBlockedAddressStore(), FakeLog()),
			in_use,
			lambda address, kind: None,
			lambda address: None,
		)


def _build_listener(transport: str, tls: _Tls | None, in_use: InUseQuery) -> Listener:
	if tls is not None:
		return tls.listener(in_use)
	if transport == "tcp":
		return _PlainTcpListener()
	# Imported lazily: the named-pipe leaf is Win32-only, and the TCP half must run anywhere.
	from nvdaMcpBridge.adapters.named_pipe_listener import NamedPipeListener

	# A unique name, so a run can neither collide with nor be satisfied by an installed bridge.
	return NamedPipeListener(rf"\\.\pipe\nvdaMcpBridgeConformance-{uuid.uuid4().hex}")


def _endpoint_spec(transport: str, endpoint: str) -> str:
	"""The endpoint in the server's --reader spelling: tls:host:port, tcp:host:port or local:name."""
	if transport in ("tls", "tcp"):
		return f"{transport}:{endpoint}"
	return "local:" + endpoint.rsplit("\\", 1)[-1]


def _session_factory(logs_dir: Path) -> SessionFactory:

	def build(transport: Transport) -> Session:
		factory = FakeAdapterFactory(speech=SCRIPTED_SPEECH)
		factory.braille_source.initial = list(INITIAL_BRAILLE)
		return build_session(
			transport,
			factory,
			logs_dir,
			READER_VERSION,
			FakeSessionSignals(),
			FakeAnnouncer(),
			FakeLogCapture(),
			FakeUserPrompter(),
			FakeGestureResolver(),
			silence_cap=CONFORMANCE_CAP,
			attended=True,
		)

	return build


def main(argv: Sequence[str] | None = None) -> int:
	parser = argparse.ArgumentParser(description="Run a headless NVDA bridge for conformance testing.")
	parser.add_argument("--transport", choices=("pipe", "tls", "tcp"), required=True)
	parser.add_argument(
		"--logs-dir",
		default=None,
		help="where session transcripts go; a temporary directory by default",
	)
	args = parser.parse_args(argv)

	transport: str = args.transport
	logs_dir = (
		Path(args.logs_dir) if args.logs_dir else Path(tempfile.mkdtemp(prefix="nvda-mcp-conformance-"))
	)

	try:
		tls = _Tls(Path(tempfile.mkdtemp(prefix="nvda-mcp-conformance-tls-"))) if transport == "tls" else None
	except ImportError as missing:
		sys.stderr.write(
			f"--transport tls needs the cryptography package, which this interpreter lacks ({missing}); "
			"run it with the bridge's environment: uv run --directory bridges/nvda python ...\n"
		)
		return 1
	server = BridgeServer(None, _session_factory(logs_dir), clock=RealClock())
	server.start(_build_listener(transport, tls, server.in_use))
	endpoint = server.status.endpoint
	if endpoint is None:
		server.stop()
		sys.stderr.write("the bridge started but reported no endpoint\n")
		return 1

	try:
		announcement = {"endpoint": _endpoint_spec(transport, endpoint)}
		if tls is not None:
			announcement |= {"pin": str(tls.pin), "password": tls.password}
		# Flushed: the driver blocks on this line.
		sys.stdout.write(json.dumps(announcement) + "\n")
		sys.stdout.flush()
		sys.stderr.write(f"conformance bridge listening on {endpoint}; transcripts in {logs_dir}\n")
		sys.stderr.flush()

		# Stdin EOF is the stop signal, so the bridge cannot outlive a dead driver.
		sys.stdin.read()
	except KeyboardInterrupt:
		pass
	finally:
		server.stop()
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
