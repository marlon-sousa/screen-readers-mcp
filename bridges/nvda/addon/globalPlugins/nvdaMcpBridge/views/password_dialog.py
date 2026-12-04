# nvdaMcpBridge views -- PasswordDialog: sets the password a TLS caller must prove.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: view; a wx.Dialog with New and Confirm password fields that stores only the hash.
# BUILT BY: views/bridge_dialog.py.
# USED BY: the bridge dialog's Set password and Change password button.
# The current password is never asked for: anyone at this keyboard can already delete the hash.

from __future__ import annotations

import gui
import wx
from gui import guiHelper
from logHandler import log

from ..adapters.ports.password_hasher import PasswordHasher
from ..domain.ports.bridge_config import BridgeConfig


class PasswordDialog(wx.Dialog):
	def __init__(self, parent: wx.Window, hasher: PasswordHasher, config: BridgeConfig) -> None:
		# Translators: Title of the dialog that sets the NVDA MCP bridge's password.
		super().__init__(parent, title=_("Bridge password"))
		self._hasher = hasher
		self._config = config

		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Label of the first password field in the bridge password dialog.
		self._new = helper.addLabeledControl(_("&New password:"), wx.TextCtrl, style=wx.TE_PASSWORD)
		# Translators: Label of the second password field, which must repeat the first.
		self._confirm = helper.addLabeledControl(_("&Confirm password:"), wx.TextCtrl, style=wx.TE_PASSWORD)
		helper.addDialogDismissButtons(wx.OK | wx.CANCEL, separated=True)
		self.Bind(wx.EVT_BUTTON, self._on_ok, id=wx.ID_OK)

		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=10, flag=wx.ALL)
		sizer.Fit(self)
		self.SetSizer(sizer)
		self._new.SetFocus()

	def _on_ok(self, evt: wx.CommandEvent) -> None:
		new, confirm = self._new.GetValue(), self._confirm.GetValue()
		self._new.ChangeValue("")
		self._confirm.ChangeValue("")
		if not new:
			# Translators: Shown when OK is pressed in the bridge password dialog with no password typed.
			self._complain(_("Type a password."))
			return
		if new != confirm:
			# Translators: Shown when the two password fields in the bridge password dialog differ.
			self._complain(_("The two passwords do not match. Type them again."))
			return
		try:
			self._config.set_password_hash(self._hasher.hash(new))
		except Exception:
			log.error("nvdaMcpBridge: could not store the bridge password", exc_info=True)
			# Translators: Shown when the bridge password could not be hashed or saved.
			self._complain(_("The password could not be saved. NVDA's log has the details."))
			return
		finally:
			del new, confirm
		self.EndModal(wx.ID_OK)

	def _complain(self, message: str) -> None:
		# Translators: Title of the message shown when the bridge password could not be set.
		gui.messageBox(message, _("Bridge password"), wx.OK | wx.ICON_ERROR, self)
		self._new.SetFocus()
