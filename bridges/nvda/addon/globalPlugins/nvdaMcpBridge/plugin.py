# nvdaMcpBridge -- the NVDA global plugin (the NVDA edge).
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: the NVDA edge; loads the persisted config, builds the listener, starts the bridge, stops it on unload
# or the panic gesture, and tells the person at the machine when another machine connects or fails to.

from __future__ import annotations

import os
import threading

import buildVersion
import globalPluginHandler
import globalVars
import gui
import ui
import wx
from logHandler import log
from scriptHandler import script

from .adapters.argon2_password_hasher import Argon2PasswordHasher
from .adapters.bridge_server import BridgeServer, ServerState, ServerStatus
from .adapters.build_listener import ListenerRefused, TlsCollaborators, build_listener
from .adapters.file_tls_identity import FileTlsIdentity
from .adapters.ini_bridge_config import IniBridgeConfig
from .adapters.json_blocked_address_store import JsonBlockedAddressStore
from .adapters.nvda_adapter_factory import NvdaAdapterFactory
from .adapters.nvda_announcer import NvdaAnnouncer
from .adapters.nvda_cue_output import NvdaCueOutput
from .adapters.nvda_gesture_resolver import NvdaGestureResolver
from .adapters.nvda_log import NvdaLog
from .adapters.nvda_log_capture import NvdaLogCapture
from .adapters.nvda_main_thread import run_on_main
from .adapters.nvda_session_signals import NvdaSessionSignals
from .adapters.nvda_user_prompter import ACK_GESTURE, NvdaUserPrompter
from .adapters.ports.cued_speech import Cue
from .adapters.ports.listener import Listener
from .adapters.ports.transport import LOCAL_PEER
from .adapters.real_clock import RealClock
from .adapters.serial_cued_speech import SerialCuedSpeech
from .adapters.simple_event_bus import SimpleEventBus
from .adapters.socket_local_addresses import SocketLocalAddresses
from .adapters.text_config_file import TextConfigFile
from .domain.controllers.address_blocks import AddressBlocks
from .domain.entities.attempt_throttle import AttemptThrottle
from .domain.entities.auth_lockout import WRONG_PASSWORDS_BEFORE_BLOCK
from .domain.entities.bridge_events import BridgeEvent, BridgeEventType
from .domain.entities.connection_mode import ConnectionMode
from .domain.entities.failed_attempt import FailedAttempt
from .domain.entities.silence_cap import SilenceCapPolicy
from .views.bridge_dialog import BridgeDialog
from .wiring import build_session


def _addon_version() -> str:
	"""Never raises: a bridge that fails to start is worse than an unknown version."""
	try:
		import addonHandler

		return str(addonHandler.getCodeAddon().manifest["version"])
	except Exception:
		return "unknown"


def _bridge_logs_dir() -> str:
	return os.path.join(globalVars.appArgs.configPath, "nvdaMcpBridge")


#: Neither the session tones nor the agent's announce cue, so a remote connection never sounds like either.
_REMOTE_CUE_HZ = 523
_REMOTE_CUE_MS = 120
_REMOTE_CUE_GAP_MS = 200


def _spoken_address(address: str) -> str:
	# Translators: Names this computer in an announcement about a connection to the MCP bridge that came
	# from a program on the same computer.
	return _("this machine") if address == LOCAL_PEER else address


def _failed_attempt_text(address: str, kind: FailedAttempt) -> str:
	if kind is FailedAttempt.WRONG_PASSWORD:
		# Translators: Spoken when a computer tries to connect to the MCP bridge with the wrong password.
		# {address} is that computer's IP address.
		return _("Wrong password from {address}").format(address=address)
	if kind is FailedAttempt.LOCKED_OUT:
		# Translators: Spoken when a computer that is blocked for repeated wrong passwords tries to connect
		# to the MCP bridge again. {address} is that computer's IP address.
		return _("Refused a connection from {address}: blocked").format(address=address)
	if kind is FailedAttempt.IN_USE:
		# Translators: Spoken when a computer tries to connect to the MCP bridge while another connection
		# is using it. {address} is that computer's IP address, or "this machine".
		return _("Refused a connection from {address}: the bridge is in use").format(address=address)
	# Translators: Spoken when a computer connects to the MCP bridge but the connection fails before its
	# password is checked. {address} is that computer's IP address.
	return _("Failed connection from {address}").format(address=address)


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	scriptCategory = _("NVDA MCP Bridge")

	def __init__(self) -> None:
		super().__init__()

		self._log = NvdaLog()
		self._cued_speech = SerialCuedSpeech(NvdaCueOutput(), self._log)
		config_path = os.path.join(_bridge_logs_dir(), "config", "config.ini")
		self._config = IniBridgeConfig(TextConfigFile(config_path), self._log)

		factory = NvdaAdapterFactory()
		clock = RealClock()
		self._tls = TlsCollaborators(
			hasher=Argon2PasswordHasher(),
			identity=FileTlsIdentity(os.path.join(_bridge_logs_dir(), "tls")),
			local_addresses=SocketLocalAddresses(),
			clock=clock,
			blocks=AddressBlocks(
				clock,
				JsonBlockedAddressStore(
					TextConfigFile(os.path.join(_bridge_logs_dir(), "config", "blocked-addresses.json"))
				),
				self._log,
			),
			in_use=lambda: self._server.in_use(),
			on_failed_attempt=self._on_failed_attempt,
			on_block=self._announce_block,
		)
		self._throttle = AttemptThrottle(clock)
		logs_dir = _bridge_logs_dir()
		nvda_version = buildVersion.version
		bridge_version = _addon_version()
		signals = NvdaSessionSignals(self._cued_speech)
		announcer = NvdaAnnouncer(self._cued_speech)
		log_capture = NvdaLogCapture()
		user_prompter = NvdaUserPrompter(self._cued_speech)
		gesture_resolver = NvdaGestureResolver()
		self._event_bus = SimpleEventBus()

		def make_session(transport):
			# Re-read on every connection, so a dialog change takes effect on the next session.
			# attended and silence_cap come from one read so they cannot drift apart.
			unattended = self._config.get_unattended()
			silence_cap = SilenceCapPolicy.from_settings(
				unattended=unattended,
				warn_after=self._config.get_silence_warn_seconds(),
				lift_after=self._config.get_silence_lift_seconds(),
			)
			return build_session(
				transport,
				factory,
				logs_dir,
				nvda_version,
				signals,
				announcer,
				log_capture,
				user_prompter,
				gesture_resolver,
				bridge_version=bridge_version,
				silence_cap=silence_cap,
				attended=not unattended,
			)

		self._server = BridgeServer(
			None,
			make_session,
			event_bus=self._event_bus,
			clock=clock,
			on_failed_attempt=self._on_failed_attempt,
		)
		self._tools_menu_item: wx.MenuItem | None = None
		self._remote_lock = threading.Lock()
		self._remote_peer: str | None = None
		self._status_token = self._event_bus.subscribe(BridgeEventType.SERVER_STATUS, self._on_server_status)

		self._register_tools_menu_item()

		if self._config.get_auto_start():
			try:
				self._server.start(self._build_listener(self._config.get_connection_mode()))
				log.info(f"nvdaMcpBridge: listening on {self._server.status.endpoint}")
			except ListenerRefused as refusal:
				log.warning(f"nvdaMcpBridge: not starting automatically. {refusal}")
			except Exception:
				# A bind failure must not break add-on load.
				log.error("nvdaMcpBridge: could not start the bridge server", exc_info=True)

	def _say_to_the_person(self, text: str) -> None:
		"""Heard in silent mode too: the live synth is spoken to directly."""
		cue = Cue((text,), hz=_REMOTE_CUE_HZ, ms=_REMOTE_CUE_MS, gap_ms=_REMOTE_CUE_GAP_MS)
		run_on_main(lambda: self._cued_speech.play(cue))

	def _build_listener(self, mode: ConnectionMode) -> Listener:
		return build_listener(mode, self._config, self._tls)

	def _on_server_status(self, event: BridgeEvent) -> None:
		"""Runs on whichever thread changed the status."""
		status: ServerStatus = event.payload
		remote = (
			status.peer if status.state is ServerState.SESSION_ACTIVE and status.peer != LOCAL_PEER else None
		)
		with self._remote_lock:
			previous, self._remote_peer = self._remote_peer, remote
		if remote is not None and remote != previous:
			# Translators: Spoken when a computer elsewhere on the network starts controlling NVDA
			# through the MCP bridge. {address} is that computer's IP address.
			self._say_to_the_person(_("Remote connection from {address}").format(address=remote))
		elif previous is not None and remote is None:
			# Translators: Spoken when the computer that was controlling NVDA over the network disconnects.
			self._say_to_the_person(_("Remote connection ended"))

	def _on_failed_attempt(self, address: str, kind: FailedAttempt) -> None:
		"""Runs on the accept thread; every report is logged, and spoken unless the throttle holds it back."""
		log.info(f"nvdaMcpBridge: failed connection attempt from {address}: {kind.value}")
		if self._throttle.admit(address):
			self._say_to_the_person(_failed_attempt_text(_spoken_address(address), kind))

	def _announce_block(self, address: str) -> None:
		log.info(f"nvdaMcpBridge: blocked {address} after {WRONG_PASSWORDS_BEFORE_BLOCK} wrong passwords")
		self._say_to_the_person(
			# Translators: Spoken when the MCP bridge blocks an address that guessed the password wrong too
			# many times in a row. {address} is that computer's IP address and {count} how many wrong
			# passwords it sent.
			_("Blocked connections from {address} after {count} wrong passwords").format(
				address=address, count=WRONG_PASSWORDS_BEFORE_BLOCK
			)
		)

	def _register_tools_menu_item(self) -> None:
		if self._tools_menu_item is not None:
			return  # already registered (reload)
		try:
			tools_menu = gui.mainFrame.sysTrayIcon.toolsMenu
		except Exception:
			return
		# Translators: Menu item in NVDA's Tools menu to open the NVDA MCP Bridge dialog.
		self._tools_menu_item = tools_menu.Append(
			wx.ID_ANY,
			_("NVDA MCP &Bridge…"),
		)
		gui.mainFrame.sysTrayIcon.Bind(
			wx.EVT_MENU, lambda evt: self._show_bridge_dialog(), self._tools_menu_item
		)

	def _remove_tools_menu_item(self) -> None:
		item = self._tools_menu_item
		if item is None:
			return
		try:
			tools_menu = gui.mainFrame.sysTrayIcon.toolsMenu
		except Exception:
			return
		tools_menu.Remove(item)
		self._tools_menu_item = None

	def _show_bridge_dialog(self) -> None:
		dlg = BridgeDialog(gui.mainFrame, self._server, self._config, self._event_bus, self._tls)
		dlg.set_plugin(self)
		dlg.ShowModal()
		dlg.Destroy()

	def start_server(self, mode: ConnectionMode) -> None:
		"""Called only while the server is stopped, so there is nothing to tear down."""
		self._config.set_connection_mode(mode)
		self._server.start(self._build_listener(mode))

	@script(
		# Translators: Input help message for the NVDA MCP bridge panic command.
		description=_("Stop the NVDA MCP bridge: end any active session and resume NVDA's speech"),
		gesture="kb:NVDA+control+shift+b",
	)
	def script_panic(self, gesture) -> None:
		# stop() joins the server thread, so speech flows again before the confirmation is queued.
		self._server.stop()
		# Translators: Announced after the panic gesture stops the bridge.
		wx.CallAfter(ui.message, _("NVDA MCP bridge stopped"))

	@script(
		# Translators: Input help message for the NVDA MCP bridge acknowledgement command.
		description=_(
			"Acknowledge a prompt from the NVDA MCP bridge: tell the agent you are done and hand control back"
		),
		gesture=f"kb:{ACK_GESTURE}",
	)
	def script_acknowledge(self, gesture) -> None:
		# Runs on NVDA's main thread, while the session thread polls the UserPrompt entity.
		session = self._server.current_session_context()
		if session is None:
			# Translators: Announced when the acknowledgement gesture is pressed
			# but no session is active.
			wx.CallAfter(ui.message, _("No bridge session to acknowledge"))
			return
		prompt = session.get_outstanding_prompt()
		if prompt is None:
			# Translators: Announced when the acknowledgement gesture is pressed
			# but no prompt is outstanding.
			wx.CallAfter(ui.message, _("No prompt to acknowledge"))
			return
		prompt.answer()
		# Translators: Announced when the acknowledgement gesture answers a prompt.
		wx.CallAfter(ui.message, _("Acknowledged"))

	def terminate(self) -> None:
		self._event_bus.unsubscribe(self._status_token)
		self._server.stop()
		self._remove_tools_menu_item()
		self._cued_speech.close()
		super().terminate()
