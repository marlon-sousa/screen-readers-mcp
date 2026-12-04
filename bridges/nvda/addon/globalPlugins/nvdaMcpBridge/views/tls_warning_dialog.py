# nvdaMcpBridge views -- TlsWarningDialog: what listening on the network grants, before it happens.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: view; a wx.Dialog with Continue and Cancel that stores the acceptance date when it should.
# BUILT BY: views/bridge_dialog.py, and plugin.py for the agent layer's S.
# USED BY: a start by hand in TLS mode, and ticking auto-start while TLS is selected.

from __future__ import annotations

import datetime

import wx
from gui import guiHelper
from logHandler import log

from ..domain.ports.bridge_config import BridgeConfig

#: NVDA reads a dialog's static text when it opens, so the message needs no control of its own.
_WRAP_PIXELS = 520


def warning_text() -> str:
	# Translators: The warning shown before the NVDA MCP bridge listens on the network.
	return _(
		"TLS lets another computer drive this one. Whoever has the bridge's password can press any key "
		"and type anything here, as you, and hear what NVDA says: that is full control of this computer "
		"while the bridge listens. Give the password only to people you trust, prefer a private network "
		"such as Tailscale or WireGuard to an open port, and stop the bridge when you are not testing. "
		"This add-on comes with no warranty; see its documentation."
	)


class TlsWarningDialog(wx.Dialog):
	"""``for_auto_start`` drops the checkbox and stores the date on Continue, since nobody answers at load."""

	def __init__(self, parent: wx.Window | None, config: BridgeConfig, *, for_auto_start: bool) -> None:
		# Translators: Title of the warning shown before the NVDA MCP bridge listens on the network.
		super().__init__(parent, title=_("Listen on the network?"))
		self._config = config
		self._for_auto_start = for_auto_start

		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		message = warning_text()
		if for_auto_start:
			# Translators: Added to the network warning when the person ticks auto-start in TLS mode.
			message += " " + _(
				"Because the bridge will also start whenever NVDA does, with nobody pressing Start, NVDA "
				"will listen on the network until you stop it."
			)
		text = wx.StaticText(self, label=message)
		text.Wrap(self.FromDIP(_WRAP_PIXELS))
		helper.addItem(text)

		self._dont_show: wx.CheckBox | None = None
		if not for_auto_start:
			# Translators: Checkbox in the network warning; when checked, Continue stores today's date and
			# the warning is not shown again.
			self._dont_show = helper.addItem(wx.CheckBox(self, label=_("&Don't show this again")))

		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Button in the network warning that lets the bridge listen.
		continue_btn = buttons.addButton(self, id=wx.ID_OK, label=_("&Continue"))
		# Translators: Button in the network warning that starts nothing.
		cancel_btn = buttons.addButton(self, id=wx.ID_CANCEL, label=_("Cancel"))
		helper.addDialogDismissButtons(buttons, separated=True)
		continue_btn.Bind(wx.EVT_BUTTON, self._on_continue)

		# Enter pressed out of habit must start nothing.
		cancel_btn.SetDefault()
		self.SetEscapeId(wx.ID_CANCEL)

		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=10, flag=wx.ALL)
		sizer.Fit(self)
		self.SetSizer(sizer)
		self.CentreOnScreen()
		cancel_btn.SetFocus()

	def _on_continue(self, evt: wx.CommandEvent) -> None:
		remember = self._for_auto_start or (self._dont_show is not None and self._dont_show.GetValue())
		if remember and self._config.get_tls_accepted_on() is None:
			try:
				self._config.set_tls_accepted_on(datetime.date.today())
			except Exception:
				# The person said yes to this start; failing to remember it only means being asked again.
				log.error("nvdaMcpBridge: could not store the network warning's acceptance", exc_info=True)
		self.EndModal(wx.ID_OK)


def confirm_tls(parent: wx.Window | None, config: BridgeConfig, *, for_auto_start: bool) -> bool:
	"""Call on NVDA's main thread; True when the person pressed Continue."""
	dialog = TlsWarningDialog(parent, config, for_auto_start=for_auto_start)
	try:
		return dialog.ShowModal() == wx.ID_OK
	finally:
		dialog.Destroy()
