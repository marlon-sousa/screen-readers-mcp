# nvdaMcpBridge views -- BridgeDialog: the bridge control UI (NVDA Tools menu).
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: view; a wx.Dialog that shows bridge status and edits the connection mode, the TLS settings,
#       auto-start, the silence cap, the quick replies and the update check.
# BUILT BY: plugin.py.
# USED BY: plugin.py's Tools menu item and the agent layer's C; plugin.py also speaks problem_text.

from __future__ import annotations

import threading
from typing import TYPE_CHECKING

import api
import gui
import ui
import wx
from gui import guiHelper
from logHandler import log
from wx.lib.expando import ExpandoTextCtrl

from ..adapters.bridge_server import BridgeServer, ServerState
from ..adapters.build_listener import TlsCollaborators
from ..adapters.ports.transport import LOCAL_PEER
from ..domain.controllers.update_check import UpdateCheck, UpdateRefused
from ..domain.entities.bridge_events import BridgeEvent, BridgeEventType
from ..domain.entities.connection_mode import ConnectionMode
from ..domain.entities.key_pin import KeyPin
from ..domain.entities.tls_consent import StartRoute, StartStep, TlsConsent
from ..domain.entities.tls_settings import TlsProblem, TlsSettings
from ..domain.ports.bridge_config import BridgeConfig
from ..domain.ports.download_store import DownloadFailed
from ..domain.ports.event_bus import EventBus
from ..domain.ports.release_feed import FeedUnavailable
from .password_dialog import PasswordDialog
from .quick_replies_dialog import QuickRepliesDialog
from .tls_warning_dialog import confirm_tls
from .unblock_dialog import UnblockDialog

if TYPE_CHECKING:
	# Importing plugin.py at runtime would be circular.
	from ..plugin import GlobalPlugin


#: Below ten seconds the cap would fire in the gap between an announce being emitted and heard;
#: see specs/wire/v1/protocol.md section 7.1.
_MIN_SECONDS = 10
_MAX_SECONDS = 900

#: Wide enough for a whole fingerprint: NVDA 2026.3.2 reads a wrapped read-only field only to the end of its
#: first line on focus, so "accepted on" was spoken without its date.
_READ_ONLY_WIDTH = 480


_COMBO_ENTRIES: tuple[ConnectionMode, ...] = (
	ConnectionMode.NAMED_PIPE,
	ConnectionMode.TLS,
)


def _mode_to_combo_index(mode: ConnectionMode) -> int:
	try:
		return _COMBO_ENTRIES.index(mode)
	except ValueError:
		return 0  # fallback: named pipe


def _combo_index_to_mode(index: int) -> ConnectionMode:
	if 0 <= index < len(_COMBO_ENTRIES):
		return _COMBO_ENTRIES[index]
	return ConnectionMode.NAMED_PIPE


def problem_text(problem: TlsProblem, address: str) -> str:
	if problem is TlsProblem.NO_ADDRESS:
		# Translators: Part of the message shown when Start is pressed and no bind address is entered.
		return _("enter a bind address")
	if problem is TlsProblem.NOT_AN_IP:
		# Translators: Part of the message shown when Start is pressed and the bind address is a host name.
		return _("the bind address is not an IP address")
	if problem is TlsProblem.NOT_THIS_MACHINE:
		# Translators: Part of the message shown when Start is pressed and the address is another machine's.
		return _("this machine has no address {address}").format(address=address)
	if problem is TlsProblem.NO_PORT:
		# Translators: Part of the message shown when Start is pressed and no port is entered.
		return _("enter a port")
	if problem is TlsProblem.BAD_PORT:
		# Translators: Part of the message shown when Start is pressed and the port is out of range.
		return _("the port must be a number from 1024 to 65535")
	if problem is TlsProblem.NO_PASSWORD:
		# Translators: Part of the message shown when Start is pressed and no password has been set.
		return _("set a password")
	# Translators: Shown when this NVDA's cryptography library has no Argon2id, so no password can be checked.
	return _("This NVDA cannot verify passwords")


def _control_for(
	problem: TlsProblem, address: wx.Window, port: wx.Window, password: wx.Window
) -> wx.Window | None:
	"""None for a problem no control in the dialog can fix."""
	if problem in (TlsProblem.NO_ADDRESS, TlsProblem.NOT_AN_IP, TlsProblem.NOT_THIS_MACHINE):
		return address
	if problem in (TlsProblem.NO_PORT, TlsProblem.BAD_PORT):
		return port
	if problem is TlsProblem.NO_PASSWORD:
		return password
	return None


class BridgeDialog(wx.Dialog):
	def __init__(
		self,
		parent: wx.Window,
		server: BridgeServer,
		config: BridgeConfig,
		event_bus: EventBus,
		tls: TlsCollaborators,
		updates: UpdateCheck,
	) -> None:
		# Translators: Title of the NVDA MCP Bridge dialog.
		super().__init__(parent, title=_("NVDA MCP Bridge"))

		self._server = server
		self._config = config
		self._event_bus = event_bus
		self._tls = tls
		self._updates = updates
		# A pressed button stays enabled while it works: disabling it would move focus to the next control.
		self._update_busy = False

		self._plugin: GlobalPlugin | None = None

		self._last_state: ServerState | None = None
		self._pin: KeyPin | None = None
		self._local_addresses: list[str] = []

		self._build_ui()
		self._init_combo_from_config()
		self._refresh()
		self._check_on_open()

		self._sub_token = self._event_bus.subscribe(BridgeEventType.SERVER_STATUS, self._on_server_status)

		self.Bind(wx.EVT_CHAR_HOOK, self._on_char_hook)
		self.Bind(wx.EVT_CLOSE, self._on_close)

	def set_plugin(self, plugin: GlobalPlugin) -> None:
		self._plugin = plugin

	def _build_ui(self) -> None:
		main_helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)

		# addLabeledControl associates the label, so NVDA reads it with the combo.
		choices = [
			# Translators: Connection mode option: named pipe.
			_("Named pipe"),
			# Translators: Connection mode option: TLS over the network, with a password.
			_("TLS"),
		]
		# Translators: Label above the connection mode combo box.
		self._mode_combo = main_helper.addLabeledControl(_("Connection mode:"), wx.Choice, choices=choices)
		self._mode_combo.Bind(wx.EVT_CHOICE, self._on_mode_changed)

		# A labelled control hides and shows its label with it, so each TLS control is shown on its own.
		# A single-line read-only wx.TextCtrl is skipped by Tab; ExpandoTextCtrl is not.
		# Translators: Label of the edit field holding the address the bridge listens on in TLS mode.
		self._address_edit = main_helper.addLabeledControl(_("&Address:"), wx.TextCtrl)
		self._address_edit.Bind(wx.EVT_TEXT, self._on_tls_field_changed)
		# Translators: Label of the edit field holding the port the bridge listens on in TLS mode.
		self._port_edit = main_helper.addLabeledControl(_("&Port:"), wx.TextCtrl)
		self._port_edit.Bind(wx.EVT_TEXT, self._on_tls_field_changed)
		# Translators: Label of the read-only field saying whether a password is set.
		self._password_status = main_helper.addLabeledControl(
			_("Password:"),
			ExpandoTextCtrl,
			style=wx.TE_READONLY,
			size=(self.FromDIP(_READ_ONLY_WIDTH), -1),
		)
		self._password_btn = main_helper.addItem(wx.Button(self))
		self._password_btn.Bind(wx.EVT_BUTTON, self._on_set_password)
		# Translators: Label of the read-only field holding the bridge's key fingerprint.
		self._fingerprint = main_helper.addLabeledControl(
			_("Key &fingerprint:"),
			ExpandoTextCtrl,
			style=wx.TE_READONLY,
			size=(self.FromDIP(_READ_ONLY_WIDTH), -1),
		)
		# Translators: Button in the bridge dialog copying the key fingerprint to the clipboard.
		self._copy_btn = main_helper.addItem(wx.Button(self, label=_("Cop&y fingerprint")))
		self._copy_btn.Bind(wx.EVT_BUTTON, self._on_copy_fingerprint)
		# Translators: Button in the bridge dialog opening the list of addresses blocked after repeated
		# wrong passwords, where a block can be lifted.
		self._unblock_btn = main_helper.addItem(wx.Button(self, label=_("Un&block addresses…")))
		self._unblock_btn.Bind(wx.EVT_BUTTON, self._on_unblock_addresses)
		# Translators: Label of the read-only field saying whether the warning about listening on the
		# network was accepted for good, and on which day.
		self._network_warning = main_helper.addLabeledControl(
			_("Network warning:"),
			ExpandoTextCtrl,
			style=wx.TE_READONLY,
			size=(self.FromDIP(_READ_ONLY_WIDTH), -1),
		)

		# Translators: Checkbox in the bridge dialog to start the bridge automatically when NVDA loads.
		self._auto_start_cb = main_helper.addItem(
			wx.CheckBox(self, label=_("Start bridge automatically when NVDA loads"))
		)
		self._auto_start_cb.Bind(wx.EVT_CHECKBOX, self._on_auto_start_changed)

		# Translators: Checkbox in the bridge dialog letting an agent's session start without the person
		# being asked to allow it first.
		self._auto_accept_cb = main_helper.addItem(
			wx.CheckBox(self, label=_("Acc&ept connections without asking"))
		)
		self._auto_accept_cb.Bind(wx.EVT_CHECKBOX, self._on_auto_accept_changed)

		# Kept off the wire so the agent cannot raise its own ceiling.
		# Translators: Checkbox in the bridge dialog declaring that nobody is sitting
		# at this machine, so a silent session is never interrupted to restore speech.
		self._unattended_cb = main_helper.addItem(
			wx.CheckBox(
				self,
				label=_(
					"This machine is &unattended (no speech time limit; connections accepted without asking)"
				),
			)
		)
		self._unattended_cb.Bind(wx.EVT_CHECKBOX, self._on_unattended_changed)

		# Translators: Label for the spin control setting how many seconds of silence
		# pass before the reader warns the person at the keyboard.
		self._warn_spin = main_helper.addLabeledControl(
			_("&Warn after (seconds):"),
			wx.SpinCtrl,
			min=_MIN_SECONDS,
			max=_MAX_SECONDS,
		)
		self._warn_spin.Bind(wx.EVT_SPINCTRL, self._on_thresholds_changed)
		# Translators: Label for the spin control setting how many seconds of silence
		# pass before the reader stops suppressing speech.
		self._lift_spin = main_helper.addLabeledControl(
			_("&Restore speech after (seconds):"),
			wx.SpinCtrl,
			min=_MIN_SECONDS,
			max=_MAX_SECONDS,
		)
		self._lift_spin.Bind(wx.EVT_SPINCTRL, self._on_thresholds_changed)

		# Translators: Button in the bridge dialog opening the list of ready-made replies offered when the
		# person writes a message to the agent.
		self._quick_replies_btn = main_helper.addItem(wx.Button(self, label=_("&Quick replies…")))
		self._quick_replies_btn.Bind(wx.EVT_BUTTON, self._on_quick_replies)

		# Translators: Checkbox in the bridge dialog to ask the project site for a newer version of the
		# bridge when the bridge starts and when this dialog opens while it runs.
		self._check_updates_cb = main_helper.addItem(
			wx.CheckBox(self, label=_("Chec&k for updates automatically"))
		)
		self._check_updates_cb.Bind(wx.EVT_CHECKBOX, self._on_check_updates_changed)
		# Translators: Label of the read-only field saying whether a newer version of the bridge is available.
		self._update_status = main_helper.addLabeledControl(
			_("Updates:"),
			ExpandoTextCtrl,
			style=wx.TE_READONLY,
			size=(self.FromDIP(_READ_ONLY_WIDTH), -1),
		)
		# Translators: Button in the bridge dialog asking the project site for a newer version now.
		self._check_btn = main_helper.addItem(wx.Button(self, label=_("Check for updates &now")))
		self._check_btn.Bind(wx.EVT_BUTTON, self._on_check_for_updates)
		# Translators: Button in the bridge dialog downloading the newer version and handing it to NVDA's
		# add-on installer.
		self._install_btn = main_helper.addItem(wx.Button(self, label=_("&Install update")))
		self._install_btn.Bind(wx.EVT_BUTTON, self._on_install_update)

		button_helper = guiHelper.ButtonHelper(wx.HORIZONTAL)

		# Translators: Button in the bridge dialog to start the server.
		self._start_btn = button_helper.addButton(self, label=_("&Start"))
		self._start_btn.Bind(wx.EVT_BUTTON, self._on_start)

		# Translators: Button in the bridge dialog to stop the server.
		self._stop_btn = button_helper.addButton(self, label=_("St&op"))
		self._stop_btn.Bind(wx.EVT_BUTTON, self._on_stop)

		# Translators: Button in the bridge dialog to close the dialog.
		close_btn = button_helper.addButton(self, label=_("&Close"))
		close_btn.Bind(wx.EVT_BUTTON, lambda evt: self._dismiss())

		main_helper.addItem(button_helper)

		# NVDA+End reads the status bar.
		self._status_bar = wx.StatusBar(self)
		main_helper.addItem(self._status_bar, flag=wx.EXPAND)

		self._main_sizer = wx.BoxSizer(wx.VERTICAL)
		self._main_sizer.Add(main_helper.sizer, border=10, flag=wx.ALL)
		self.SetSizer(self._main_sizer)

	def _tls_controls(self) -> tuple[wx.Window, ...]:
		return (
			self._address_edit,
			self._port_edit,
			self._password_status,
			self._password_btn,
			self._fingerprint,
			self._copy_btn,
			self._unblock_btn,
			self._network_warning,
		)

	def _init_combo_from_config(self) -> None:
		"""Called once at open; _refresh never resets these, which belong to the user while open."""
		mode = self._config.get_connection_mode()
		self._mode_combo.SetSelection(_mode_to_combo_index(mode))
		self._warn_spin.SetValue(int(self._config.get_silence_warn_seconds()))
		self._lift_spin.SetValue(int(self._config.get_silence_lift_seconds()))
		# ChangeValue sends no EVT_TEXT, so opening the dialog writes nothing back.
		self._address_edit.ChangeValue(self._config.get_tls_address() or "")
		port = self._config.get_tls_port()
		self._port_edit.ChangeValue("" if port is None else str(port))
		self._show_tls(self._selected_mode() is ConnectionMode.TLS)
		self._check_updates_cb.SetValue(self._config.get_check_updates())
		self._show_update()

	def _update_text(self) -> str:
		update = self._updates.update
		if update is not None:
			# Translators: The Updates field's value when a newer bridge is published. {latest} is its
			# version and {current} the version installed.
			return _("version {latest} is available; this is {current}").format(
				latest=update.release.version, current=update.current
			)
		if self._updates.failed:
			# Translators: The Updates field's value when the list of releases could not be read.
			return _("could not check; NVDA's log says why")
		if self._updates.checked:
			# Translators: The Updates field's value when no newer bridge is published.
			return _("this is the newest version")
		# Translators: The Updates field's value before any check was made.
		return _("not checked yet")

	def _show_update(self) -> None:
		self._update_status.ChangeValue(self._update_text())
		self._install_btn.Enable(self._updates.update is not None)

	def _selected_mode(self) -> ConnectionMode:
		return _combo_index_to_mode(self._mode_combo.GetSelection())

	def _show_tls(self, show: bool) -> None:
		if show:
			self._load_identity()
			self._local_addresses = self._tls.local_addresses.addresses()
		for control in self._tls_controls():
			control.Show(show)
		self._update_tls()
		self._main_sizer.Fit(self)
		self.Layout()

	def _load_identity(self) -> None:
		"""Creates the identity the first time TLS mode is shown, so the pin exists before a server dials."""
		if self._pin is not None:
			return
		try:
			self._pin = KeyPin.from_spki_der(self._tls.identity.load_or_create().spki_der)
		except Exception:
			log.error("nvdaMcpBridge: could not load or create the TLS identity", exc_info=True)

	def _settings(self) -> TlsSettings:
		return TlsSettings(
			address=self._address_edit.GetValue(),
			port=self._port_edit.GetValue(),
			password_hash=self._config.get_password_hash(),
			can_verify=self._tls.hasher.available(),
			local_addresses=self._local_addresses,
		)

	def _update_tls(self) -> None:
		"""Re-derives the password and fingerprint controls from the stored hash and the pin."""
		has_password = bool(self._config.get_password_hash())
		self._password_status.ChangeValue(
			# Translators: The password field's value in the bridge dialog when a password is stored.
			_("set")
			if has_password
			# Translators: The password field's value in the bridge dialog when no password is stored.
			else _("not set")
		)
		self._password_btn.SetLabel(
			# Translators: Button opening the password dialog when a password is already set.
			_("C&hange password…")
			if has_password
			# Translators: Button opening the password dialog when no password is set yet.
			else _("Set passwor&d…")
		)
		# Translators: The fingerprint field's value when the bridge's key could not be read or made.
		self._fingerprint.ChangeValue(str(self._pin) if self._pin is not None else _("unavailable"))
		accepted_on = self._config.get_tls_accepted_on()
		self._network_warning.ChangeValue(
			# Translators: The network warning field's value once the warning was accepted for good.
			# {date} is the day it was accepted, written year-month-day.
			_("accepted on {date}").format(date=accepted_on.isoformat())
			if accepted_on is not None
			# Translators: The network warning field's value while the warning is shown at every start.
			else _("shown before every start")
		)
		self._update_start_button()

	def _update_start_button(self) -> None:
		self._start_btn.Enable(self._server.status.state is ServerState.STOPPED)

	def _refuse(self, settings: TlsSettings, problems: list[TlsProblem], message: str) -> None:
		"""Says everything that is missing, then puts focus on the control that fixes the first of it."""
		address = settings.address.strip() if settings.address else ""
		details = "\n".join(problem_text(problem, address) for problem in problems)
		gui.messageBox(f"{message}\n{details}", self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
		target = _control_for(problems[0], self._address_edit, self._port_edit, self._password_btn)
		if target is not None:
			target.SetFocus()
			if isinstance(target, wx.TextCtrl):
				target.SelectAll()

	def _refresh(self, *, announce: bool = True) -> None:
		status = self._server.status
		new_state = status.state
		stopped = new_state is ServerState.STOPPED

		if announce:
			self._announce_transition(self._last_state, new_state)
			self._last_state = new_state

		if new_state is ServerState.STOPPED:
			# Translators: Shown in the bridge dialog status bar when stopped.
			self._status_bar.SetStatusText(_("Stopped"))
		elif new_state is ServerState.LISTENING:
			endpoint = status.endpoint or "?"
			# Translators: Shown in the bridge dialog status bar when listening.
			# {endpoint} is the pipe name or host:port.
			self._status_bar.SetStatusText(_("Listening on {endpoint}").format(endpoint=endpoint))
		else:  # SESSION_ACTIVE
			# Translators: Who holds the session, when it was opened from this same machine.
			peer = _("this machine") if status.peer in (None, LOCAL_PEER) else status.peer
			# Translators: Shown in the bridge dialog status bar when a client is connected.
			# {peer} is "this machine" or the remote computer's IP address.
			self._status_bar.SetStatusText(_("Client connected from {peer}").format(peer=peer))

		self._mode_combo.Enable(stopped)
		self._address_edit.Enable(stopped)
		self._port_edit.Enable(stopped)

		self._update_start_button()
		self._stop_btn.Enable(not stopped)

		self._auto_start_cb.SetValue(self._config.get_auto_start())

		self._show_unattended(self._config.get_unattended())

	def _show_unattended(self, unattended: bool) -> None:
		"""Unattended forces auto-accept on screen only; the stored choice comes back when it is unticked."""
		self._unattended_cb.SetValue(unattended)
		self._warn_spin.Enable(not unattended)
		self._lift_spin.Enable(not unattended)
		self._auto_accept_cb.SetValue(unattended or self._config.get_auto_accept())
		self._auto_accept_cb.Enable(not unattended)

	@staticmethod
	def _announce_transition(old: ServerState | None, new: ServerState) -> None:
		if old is None:
			return
		if old is ServerState.STOPPED and new is ServerState.LISTENING:
			# Translators: Announced when the bridge starts listening.
			ui.message(_("Bridge started"))
		elif old is not ServerState.STOPPED and new is ServerState.STOPPED:
			# Translators: Announced when the bridge stops.
			ui.message(_("Bridge stopped"))
		elif new is ServerState.SESSION_ACTIVE:
			# Translators: Announced when a client connects.
			ui.message(_("Client connected"))
		elif old is ServerState.SESSION_ACTIVE and new is ServerState.LISTENING:
			# Translators: Announced when a client disconnects.
			ui.message(_("Client disconnected"))

	def _on_server_status(self, event: BridgeEvent) -> None:
		"""Called on an arbitrary thread; marshal to the main thread before touching wx."""
		wx.CallAfter(self._handle_status_change, event)

	def _handle_status_change(self, event: BridgeEvent) -> None:
		old = self._last_state
		new = event.payload.state
		self._refresh()

		if old is ServerState.STOPPED and new is ServerState.LISTENING:
			self._stop_btn.SetFocus()
		elif old is not ServerState.STOPPED and new is ServerState.STOPPED:
			self._mode_combo.SetFocus()

	def _on_mode_changed(self, evt: wx.CommandEvent) -> None:
		self._show_tls(self._selected_mode() is ConnectionMode.TLS)

	def _on_tls_field_changed(self, evt: wx.CommandEvent) -> None:
		"""Stores a field only once it is valid, so config.ini never holds an address that cannot be bound."""
		settings = self._settings()
		address, port = settings.bind_address, settings.bind_port
		if address is not None and address != self._config.get_tls_address():
			self._config.set_tls_address(address)
		if port is not None and port != self._config.get_tls_port():
			self._config.set_tls_port(port)
		self._update_tls()
		self._main_sizer.Fit(self)
		self.Layout()

	def _on_set_password(self, evt: wx.CommandEvent) -> None:
		if not self._tls.hasher.available():
			gui.messageBox(
				problem_text(TlsProblem.CANNOT_VERIFY, ""), self.GetTitle(), wx.OK | wx.ICON_ERROR, self
			)
			return
		dialog = PasswordDialog(self, self._tls.hasher, self._config)
		try:
			dialog.ShowModal()
		finally:
			dialog.Destroy()
		self._update_tls()
		self._password_btn.SetFocus()

	def _on_copy_fingerprint(self, evt: wx.CommandEvent) -> None:
		if self._pin is not None:
			api.copyToClip(str(self._pin), notify=True)
			return
		gui.messageBox(
			# Translators: Shown when Copy fingerprint is pressed and the bridge's key is unavailable.
			_("The key fingerprint is unavailable: this bridge's key could not be read or made."),
			self.GetTitle(),
			wx.OK | wx.ICON_ERROR,
			self,
		)

	def _on_unblock_addresses(self, evt: wx.CommandEvent) -> None:
		dialog = UnblockDialog(self, self._tls.blocks)
		try:
			dialog.ShowModal()
		finally:
			dialog.Destroy()
		self._unblock_btn.SetFocus()

	def _on_quick_replies(self, evt: wx.CommandEvent) -> None:
		dialog = QuickRepliesDialog(self, self._config)
		try:
			dialog.ShowModal()
		finally:
			dialog.Destroy()
		self._quick_replies_btn.SetFocus()

	def _on_auto_start_changed(self, evt: wx.CommandEvent) -> None:
		ticked = self._auto_start_cb.GetValue()
		if ticked and self._consent().asks_when_auto_start_ticked(self._selected_mode()):
			if not confirm_tls(self, self._config, for_auto_start=True):
				self._auto_start_cb.SetValue(False)
				self._auto_start_cb.SetFocus()
				return
			self._update_tls()
			self._auto_start_cb.SetFocus()
		self._config.set_auto_start(ticked)

	def _consent(self) -> TlsConsent:
		return TlsConsent(self._config.get_tls_accepted_on())

	def _on_check_updates_changed(self, evt: wx.CommandEvent) -> None:
		self._config.set_check_updates(self._check_updates_cb.GetValue())

	def _on_check_for_updates(self, evt: wx.CommandEvent) -> None:
		self._start_check(speak=True)

	def _check_on_open(self) -> None:
		"""A stopped bridge touches nothing, so only a running one checks when its dialog opens."""
		if self._config.get_check_updates() and self._server.status.state is not ServerState.STOPPED:
			self._start_check(speak=False)

	def _start_check(self, *, speak: bool) -> None:
		"""``speak`` says the answer aloud, for a check the person asked for; on opening, NVDA is reading."""
		if self._update_busy:
			return
		self._update_busy = True
		# Translators: The Updates field's value while the project site is being asked.
		self._update_status.ChangeValue(_("checking…"))
		threading.Thread(
			target=self._check_in_background, args=(speak,), name="nvdaMcpBridge-update", daemon=True
		).start()

	def _check_in_background(self, speak: bool) -> None:
		try:
			self._updates.check()
		except FeedUnavailable as error:
			log.info(f"nvdaMcpBridge: could not check for updates: {error}")
		wx.CallAfter(self._checked, speak)

	def _checked(self, speak: bool) -> None:
		if not self:
			return
		self._update_busy = False
		self._show_update()
		if speak:
			ui.message(self._update_text())

	def _on_install_update(self, evt: wx.CommandEvent) -> None:
		if self._update_busy:
			return
		self._update_busy = True
		# Translators: The Updates field's value while the newer bridge is downloaded.
		self._update_status.ChangeValue(_("downloading…"))
		ui.message(self._update_status.GetValue())
		threading.Thread(
			target=self._install_in_background, name="nvdaMcpBridge-install", daemon=True
		).start()

	def _install_in_background(self) -> None:
		try:
			self._updates.install()
			refused = None
		except (UpdateRefused, DownloadFailed) as error:
			log.error(f"nvdaMcpBridge: the update was not installed: {error}")
			refused = str(error)
		wx.CallAfter(self._installed, refused)

	def _installed(self, refused: str | None) -> None:
		if not self:
			return
		self._update_busy = False
		self._show_update()
		if refused is None:
			# Translators: Spoken when the newer bridge was downloaded and checked; NVDA's own add-on
			# installer then asks to install it and to restart.
			ui.message(_("Downloaded. NVDA will ask you to install it."))
			return
		gui.messageBox(
			# Translators: Shown when the newer bridge could not be downloaded or did not match the
			# release list's checksum. {reason} is the reason, in English.
			_("The update was not installed: {reason}").format(reason=refused),
			self.GetTitle(),
			wx.OK | wx.ICON_ERROR,
			self,
		)
		self._install_btn.SetFocus()

	def _on_unattended_changed(self, evt: wx.CommandEvent) -> None:
		unattended = self._unattended_cb.GetValue()
		self._config.set_unattended(unattended)
		self._show_unattended(unattended)

	def _on_auto_accept_changed(self, evt: wx.CommandEvent) -> None:
		self._config.set_auto_accept(self._auto_accept_cb.GetValue())

	def _on_thresholds_changed(self, evt: wx.SpinEvent) -> None:
		"""Nudge rather than refuse: a spin control passes through crossed-over values."""
		warn = self._warn_spin.GetValue()
		lift = self._lift_spin.GetValue()
		if lift <= warn:
			if evt.GetEventObject() is self._warn_spin:
				lift = min(warn + 1, _MAX_SECONDS)
				warn = min(warn, lift - 1)
				self._lift_spin.SetValue(lift)
				self._warn_spin.SetValue(warn)
			else:
				warn = max(lift - 1, _MIN_SECONDS)
				lift = max(lift, warn + 1)
				self._warn_spin.SetValue(warn)
				self._lift_spin.SetValue(lift)
		self._config.set_silence_warn_seconds(float(warn))
		self._config.set_silence_lift_seconds(float(lift))

	def _on_start(self, evt: wx.CommandEvent) -> None:
		new_mode = self._selected_mode()
		if new_mode is ConnectionMode.TLS:
			settings = self._settings()
			problems = settings.problems()
			if problems:
				# Translators: First line of the message shown when Start is pressed in TLS mode with
				# something missing; the problems follow, one per line.
				self._refuse(settings, problems, _("The bridge cannot start yet:"))
				return
		if self._consent().before_start(new_mode, StartRoute.BY_HAND) is StartStep.ASK_FIRST:
			accepted = confirm_tls(self, self._config, for_auto_start=False)
			self._update_tls()
			if not accepted:
				self._start_btn.SetFocus()
				return
		if self._plugin is not None:
			try:
				self._plugin.start_server(new_mode)
			except Exception:
				log.error("nvdaMcpBridge: could not start the bridge server", exc_info=True)
				return

	def _on_stop(self, evt: wx.CommandEvent) -> None:
		self._server.stop()

	def _dismiss(self) -> None:
		"""The single teardown path for Close, Escape and Alt+F4; it does not stop the server."""
		self._event_bus.unsubscribe(self._sub_token)
		self.EndModal(wx.ID_CANCEL)

	def _on_char_hook(self, evt: wx.KeyEvent) -> None:
		if evt.GetKeyCode() == wx.WXK_ESCAPE:
			self._dismiss()
		else:
			evt.Skip()

	def _on_close(self, evt: wx.CloseEvent) -> None:
		self._dismiss()
		evt.Skip()
