# nvdaMcpBridge views -- QuickRepliesDialog: edits the replies offered in the message dialog.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: view; a wx.Dialog with a multi-line field holding one quick reply per line, OK and Cancel.
# BUILT BY: views/bridge_dialog.py.
# USED BY: the bridge dialog's Quick replies button; stores the list through BridgeConfig on OK.

from __future__ import annotations

import wx
from gui import guiHelper

from ..domain.ports.bridge_config import BridgeConfig


class QuickRepliesDialog(wx.Dialog):
	def __init__(self, parent: wx.Window, config: BridgeConfig) -> None:
		# Translators: Title of the dialog that edits the quick replies offered when writing to the agent.
		super().__init__(parent, title=_("Quick replies"))
		self._config = config

		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self._edit = helper.addLabeledControl(
			# Translators: Label of the field holding the quick replies, one per line.
			_("&Quick replies, one per line:"),
			wx.TextCtrl,
			style=wx.TE_MULTILINE,
			size=self.FromDIP(wx.Size(400, 200)),
		)
		self._edit.ChangeValue("\n".join(config.get_quick_replies()))

		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		ok_btn = buttons.addButton(self, id=wx.ID_OK)
		ok_btn.Bind(wx.EVT_BUTTON, self._on_ok)
		buttons.addButton(self, id=wx.ID_CANCEL)
		helper.addDialogDismissButtons(buttons, separated=True)
		self.SetEscapeId(wx.ID_CANCEL)

		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=10, flag=wx.ALL | wx.EXPAND, proportion=1)
		sizer.Fit(self)
		self.SetSizer(sizer)
		self._edit.SetFocus()

	def _on_ok(self, evt: wx.CommandEvent) -> None:
		self._config.set_quick_replies(self._edit.GetValue().splitlines())
		self.EndModal(wx.ID_OK)
