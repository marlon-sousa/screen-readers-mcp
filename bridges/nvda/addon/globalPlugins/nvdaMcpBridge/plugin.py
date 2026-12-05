# nvdaMcpBridge -- the NVDA global plugin (the NVDA edge).
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: the NVDA edge; loads the persisted config, builds the listener, starts and stops the bridge, binds the
# agent layer, tells the person at the machine when another machine connects or fails to, and checks for a
# newer bridge each time it starts.

from __future__ import annotations

import os
import threading

import buildVersion
import globalPluginHandler
import globalVars
import gui
import tones
import ui
import wx
from logHandler import log
from scriptHandler import script

from . import protocol
from .adapters.argon2_password_hasher import Argon2PasswordHasher
from .adapters.bridge_server import BridgeServer, ServerState, ServerStatus
from .adapters.build_listener import ListenerRefused, TlsCollaborators, build_listener, tls_settings
from .adapters.file_tls_identity import FileTlsIdentity
from .adapters.ini_bridge_config import IniBridgeConfig
from .adapters.json_blocked_address_store import JsonBlockedAddressStore
from .adapters.json_release_feed import JsonReleaseFeed
from .adapters.nvda_adapter_factory import NvdaAdapterFactory
from .adapters.nvda_addon_installer import NvdaAddonInstaller
from .adapters.nvda_announcer import NvdaAnnouncer
from .adapters.nvda_connection_prompt import NvdaConnectionPrompt
from .adapters.nvda_cue_output import NvdaCueOutput, speak_past_capture
from .adapters.nvda_gesture_resolver import NvdaGestureResolver
from .adapters.nvda_log import NvdaLog
from .adapters.nvda_log_capture import NvdaLogCapture
from .adapters.nvda_machine_describer import NvdaMachineDescriber
from .adapters.nvda_main_thread import run_on_main
from .adapters.nvda_message_dialog import NvdaMessageDialog
from .adapters.nvda_session_signals import NvdaSessionSignals
from .adapters.nvda_user_prompter import AGENT_LAYER_GESTURE, NvdaUserPrompter
from .adapters.ports.cued_speech import Cue
from .adapters.ports.listener import Listener
from .adapters.ports.transport import LOCAL_PEER
from .adapters.real_clock import RealClock
from .adapters.serial_cued_speech import SerialCuedSpeech
from .adapters.simple_event_bus import SimpleEventBus
from .adapters.socket_local_addresses import SocketLocalAddresses
from .adapters.text_config_file import TextConfigFile
from .adapters.urllib_download_store import UrllibDownloadStore
from .adapters.urllib_fetcher import UrllibFetcher
from .domain.controllers.address_blocks import AddressBlocks
from .domain.controllers.commands.session_context import SessionContext
from .domain.controllers.talk_to_agent import TalkToAgent
from .domain.controllers.update_check import UpdateCheck
from .domain.entities.agent_layer import AgentLayer, LayerAct
from .domain.entities.attempt_throttle import AttemptThrottle
from .domain.entities.auth_lockout import WRONG_PASSWORDS_BEFORE_BLOCK
from .domain.entities.bridge_events import BridgeEvent, BridgeEventType
from .domain.entities.connection_mode import ConnectionMode
from .domain.entities.failed_attempt import FailedAttempt
from .domain.entities.silence_cap import SilenceCapPolicy
from .domain.entities.tls_consent import StartRoute, StartStep, TlsConsent
from .domain.ports.release_feed import FeedUnavailable
from .views.bridge_dialog import BridgeDialog, problem_text
from .views.tls_warning_dialog import confirm_tls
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


#: Low and short, unlike every bridge cue, so a mistyped key in the agent layer is never silent.
_LAYER_ERROR_HZ = 150
_LAYER_ERROR_MS = 120


def _quick_replies() -> tuple[str, ...]:
	return (
		# Translators: A ready-made reply the person can send to the AI agent.
		_("Yes"),
		# Translators: A ready-made reply the person can send to the AI agent.
		_("No"),
		# Translators: A ready-made reply the person can send to the AI agent.
		_("Done"),
		# Translators: A ready-made reply the person can send to the AI agent.
		_("Wait, I'm checking something"),
		# Translators: A ready-made reply the person can send to the AI agent.
		_("Stop what you're doing"),
	)


def _layer_key(gesture) -> str:
	"""The key after the ``kb:`` source, such as ``a`` or ``escape``; empty for a gesture that is no key."""
	for identifier in gesture.normalizedIdentifiers:
		if identifier.startswith("kb:"):
			return identifier[len("kb:") :]
	return ""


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
		self._config = IniBridgeConfig(TextConfigFile(config_path), self._log, _quick_replies())
		self._layer = AgentLayer()
		self._message_dialog: NvdaMessageDialog | None = None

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
		machine = NvdaMachineDescriber()
		self._event_bus = SimpleEventBus()
		user_agent = f"nvdaMcpBridge/{bridge_version}"
		self._updates = UpdateCheck(
			JsonReleaseFeed(UrllibFetcher(user_agent)),
			UrllibDownloadStore(user_agent),
			NvdaAddonInstaller(),
			version=bridge_version,
			protocol=protocol.PROTOCOL_VERSION,
		)
		self._listening = False

		def make_session(transport):
			# Re-read on every connection, so a dialog change takes effect on the next session.
			# attended and silence_cap come from one read so they cannot drift apart.
			unattended = self._config.get_unattended()
			asks = not unattended and not self._config.get_auto_accept()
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
				machine,
				bridge_version=bridge_version,
				silence_cap=silence_cap,
				attended=not unattended,
				connection_prompt=NvdaConnectionPrompt(self._cued_speech) if asks else None,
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
			self._start_automatically()

	def _start_automatically(self) -> None:
		mode = self._config.get_connection_mode()
		step = self._consent().before_start(mode, StartRoute.AUTOMATIC)
		if step is StartStep.REFUSE:
			log.warning("nvdaMcpBridge: not starting automatically: the network warning was never accepted")
			self._say_to_the_person(
				# Translators: Spoken at NVDA start when the bridge is set to start automatically in TLS
				# mode but nobody has accepted the warning about listening on the network.
				_(
					"The bridge did not start automatically: its network warning has not been accepted. "
					"Start it once by hand to accept it."
				)
			)
			return
		try:
			self._server.start(self._build_listener(mode))
			log.info(f"nvdaMcpBridge: listening on {self._server.status.endpoint}")
		except ListenerRefused as refusal:
			log.warning(f"nvdaMcpBridge: not starting automatically. {refusal}")
			return
		except Exception:
			# A bind failure must not break add-on load.
			log.error("nvdaMcpBridge: could not start the bridge server", exc_info=True)
			return
		if step is not StartStep.START_AND_ANNOUNCE:
			return
		endpoint = self._server.status.endpoint or "?"
		if mode is ConnectionMode.TLS:
			# Translators: Spoken every time the bridge starts by itself on the network when NVDA loads.
			# {endpoint} is the address and port it listens on.
			text = _(
				"NVDA MCP bridge started automatically, listening on the network at {endpoint}. An agent "
				"connected to it, from this or another computer, can take full control of this computer; see "
				"the documentation to understand the risks."
			)
		else:
			# Translators: Spoken every time the bridge starts by itself on its local pipe when NVDA loads.
			# {endpoint} is the pipe's name.
			text = _(
				"NVDA MCP bridge started automatically, listening on {endpoint}. An agent connected to it "
				"can take full control of this computer; see the documentation."
			)
		self._say_to_the_person(text.format(endpoint=endpoint))

	def _consent(self) -> TlsConsent:
		return TlsConsent(self._config.get_tls_accepted_on())

	def _say_to_the_person(self, text: str) -> None:
		"""Heard in silent mode too: the live synth is spoken to directly."""
		cue = Cue((text,), hz=_REMOTE_CUE_HZ, ms=_REMOTE_CUE_MS, gap_ms=_REMOTE_CUE_GAP_MS)
		run_on_main(lambda: self._cued_speech.play(cue))

	def _build_listener(self, mode: ConnectionMode) -> Listener:
		return build_listener(mode, self._config, self._tls)

	def _on_server_status(self, event: BridgeEvent) -> None:
		"""Runs on whichever thread changed the status."""
		status: ServerStatus = event.payload
		self._check_when_started(status.state)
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

	def _check_when_started(self, state: ServerState) -> None:
		with self._remote_lock:
			started = not self._listening and state is not ServerState.STOPPED
			self._listening = state is not ServerState.STOPPED
		if started and self._config.get_check_updates():
			threading.Thread(target=self._check_for_updates, name="nvdaMcpBridge-update", daemon=True).start()

	def _check_for_updates(self) -> None:
		try:
			self._updates.check()
		except FeedUnavailable as error:
			log.info(f"nvdaMcpBridge: could not check for updates: {error}")
			return
		update = self._updates.unannounced()
		if update is None:
			return
		log.info(f"nvdaMcpBridge: version {update.release.version} is available; this is {update.current}")
		self._say_to_the_person(
			# Translators: Spoken once per NVDA run when the bridge starts and a newer version is published.
			# {version} is the newer version.
			_(
				"NVDA MCP Bridge {version} is available. To install it, press NVDA control shift A, then C, "
				"and choose Install update."
			).format(version=update.release.version)
		)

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
		dlg = BridgeDialog(
			gui.mainFrame, self._server, self._config, self._event_bus, self._tls, self._updates
		)
		dlg.set_plugin(self)
		dlg.ShowModal()
		dlg.Destroy()

	def start_server(self, mode: ConnectionMode) -> None:
		"""Called only while the server is stopped, so there is nothing to tear down."""
		self._config.set_connection_mode(mode)
		self._server.start(self._build_listener(mode))

	def getScript(self, gesture):
		# NVDA executes a lone modifier's key-down as a gesture, so Control pressed to silence speech must
		# not count as the layer's key; nor must the layer gesture itself, which re-arms.
		own = super().getScript(gesture)
		if not self._layer.armed or getattr(gesture, "isModifier", False) or own == self.script_agent_layer:
			return own
		return self.script_agentLayerKey

	@script(
		# Translators: Input help message for the command that enters the NVDA MCP bridge's agent layer.
		description=_(
			"Agent mode: then A to acknowledge, M to send a message, C to configure, "
			"S to start or stop the bridge, P for panic, H for help"
		),
		gesture=f"kb:{AGENT_LAYER_GESTURE}",
	)
	def script_agent_layer(self, gesture) -> None:
		self._layer.arm()
		# Translators: Spoken when the agent layer is entered; the next key chooses what happens.
		self._tell(_("Agent mode"))

	def script_agentLayerKey(self, gesture) -> None:
		act = self._layer.press(_layer_key(gesture))
		if act is LayerAct.ACKNOWLEDGE:
			self._acknowledge()
		elif act is LayerAct.MESSAGE:
			self._message()
		elif act is LayerAct.CONFIGURE:
			wx.CallAfter(self._popup_bridge_dialog)
		elif act is LayerAct.START_OR_STOP:
			self._start_or_stop()
		elif act is LayerAct.PANIC:
			self._panic()
		elif act is LayerAct.HELP:
			# Translators: Spoken by H in the agent layer, which stays armed so the next key still counts.
			self._tell(_("A acknowledge, M message, C configure, S start or stop, P panic, Escape leave"))
		elif act is LayerAct.LEAVE_WITH_ERROR:
			tones.beep(_LAYER_ERROR_HZ, _LAYER_ERROR_MS)

	def _tell(self, text: str) -> None:
		"""Main thread only; a session that is suppressing speech would otherwise swallow the words."""
		ctx = self._server.current_session_context()
		if ctx is not None and ctx.adapters is not None and ctx.adapters.speech_source.is_suppressing():
			speak_past_capture([text])
		else:
			ui.message(text)

	def _agent_session(self) -> SessionContext | None:
		"""None unless an agent has completed hello and its session is not ending."""
		ctx = self._server.current_session_context()
		if ctx is None or ctx.adapters is None or ctx.conversation.closed:
			return None
		return ctx

	def _no_agent(self) -> None:
		# Translators: Spoken when A or M is pressed in the agent layer and no agent is connected.
		self._tell(_("No agent is connected"))

	def _acknowledge(self) -> None:
		ctx = self._agent_session()
		if ctx is None:
			self._no_agent()
			return
		prompt = ctx.get_outstanding_prompt()
		if prompt is None or not prompt.open:
			# Translators: Spoken when A is pressed in the agent layer and the agent asked nothing.
			self._tell(_("Nothing to acknowledge"))
			return
		prompt.answer()
		# Translators: Spoken when A in the agent layer answers the agent's question.
		self._tell(_("Acknowledged"))

	def _message(self) -> None:
		ctx = self._agent_session()
		if ctx is None:
			self._no_agent()
			return
		dialog = self._message_dialog
		if dialog is not None and dialog.bring_to_front():
			return
		dialog = NvdaMessageDialog()
		self._message_dialog = dialog
		talk = TalkToAgent(ctx, dialog, self._config.get_quick_replies())
		threading.Thread(
			target=self._talk, args=(talk, dialog), name="nvdaMcpBridge-message", daemon=True
		).start()

	def _talk(self, talk: TalkToAgent, dialog: NvdaMessageDialog) -> None:
		try:
			talk.run()
		except Exception:
			log.error("nvdaMcpBridge: the message to the agent failed", exc_info=True)
		finally:
			if self._message_dialog is dialog:
				self._message_dialog = None

	def _start_or_stop(self) -> None:
		if self._server.status.state is not ServerState.STOPPED:
			self._server.stop()
			# Translators: Spoken when S in the agent layer stops the bridge.
			self._tell(_("Bridge stopped"))
			return
		self._start_from_layer()

	def _start_from_layer(self) -> None:
		"""The dialog's Start, with the problems spoken instead of shown."""
		mode = self._config.get_connection_mode()
		if mode is ConnectionMode.TLS:
			settings = tls_settings(self._config, self._tls)
			problems = settings.problems()
			if problems:
				address = settings.address.strip() if settings.address else ""
				details = ", ".join(problem_text(problem, address) for problem in problems)
				# Translators: Spoken when S in the agent layer cannot start the bridge. {problems} lists what
				# is missing, such as "set a password".
				refusal = _(
					"The bridge cannot start yet: {problems}. Press NVDA control shift A, then C, to fix it"
				)
				self._tell(refusal.format(problems=details))
				return
		if self._consent().before_start(mode, StartRoute.BY_HAND) is StartStep.ASK_FIRST:
			# The script returns first, as C does, so the dialog is not opened inside a gesture.
			wx.CallAfter(self._ask_then_start, mode)
			return
		self._start_and_tell(mode)

	def _ask_then_start(self, mode: ConnectionMode) -> None:
		gui.mainFrame.prePopup()
		try:
			accepted = confirm_tls(gui.mainFrame, self._config, for_auto_start=False)
		finally:
			gui.mainFrame.postPopup()
		if not accepted:
			# Translators: Spoken when the network warning opened by S in the agent layer is cancelled.
			self._tell(_("Bridge not started"))
			return
		if self._server.status.state is not ServerState.STOPPED:
			return
		self._start_and_tell(mode)

	def _start_and_tell(self, mode: ConnectionMode) -> None:
		try:
			self.start_server(mode)
		except Exception:
			log.error("nvdaMcpBridge: could not start the bridge server", exc_info=True)
			# Translators: Spoken when S in the agent layer tried to start the bridge and it failed.
			self._tell(_("The bridge could not start; NVDA's log says why"))
			return
		# Translators: Spoken when S in the agent layer starts the bridge. {endpoint} is the pipe name or
		# the address and port it listens on.
		self._tell(_("Bridge listening on {endpoint}").format(endpoint=self._server.status.endpoint or "?"))

	def _panic(self) -> None:
		# stop() joins the server thread, so speech flows again before the confirmation is spoken.
		self._server.stop()
		# Translators: Announced after the panic key in the agent layer stops the bridge.
		self._tell(_("NVDA MCP bridge stopped"))

	def _popup_bridge_dialog(self) -> None:
		gui.mainFrame.prePopup()
		try:
			self._show_bridge_dialog()
		finally:
			gui.mainFrame.postPopup()

	def terminate(self) -> None:
		self._event_bus.unsubscribe(self._status_token)
		self._server.stop()
		self._remove_tools_menu_item()
		self._cued_speech.close()
		super().terminate()
