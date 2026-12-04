# nvdaMcpBridge views -- UnblockDialog: lists the blocked addresses and lifts a block.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: view; a wx.Dialog with a report list of blocked addresses, an Unblock button and Close.
# BUILT BY: views/bridge_dialog.py.
# USED BY: the bridge dialog's Unblock addresses button.

from __future__ import annotations

import time

import ui
import wx
from gui import guiHelper, nvdaControls

from ..domain.controllers.address_blocks import AddressBlocks
from ..domain.entities.blocked_address import BlockedAddress


def _local_time(epoch_seconds: float) -> str:
	return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(epoch_seconds))


class UnblockDialog(wx.Dialog):
	def __init__(self, parent: wx.Window, blocks: AddressBlocks) -> None:
		# Translators: Title of the dialog that lists the addresses the NVDA MCP bridge has blocked.
		super().__init__(parent, title=_("Unblock addresses"))
		self._blocks = blocks
		self._rows: list[BlockedAddress] = blocks.blocked()

		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self._list = helper.addLabeledControl(
			# Translators: Label of the list of addresses the bridge blocked after repeated wrong passwords.
			_("&Blocked addresses:"),
			nvdaControls.AutoWidthColumnListCtrl,
			style=wx.LC_REPORT | wx.LC_SINGLE_SEL,
		)
		# Translators: Column of the blocked addresses list holding the blocked IP address.
		self._list.AppendColumn(_("Address"), width=self.FromDIP(150))
		# Translators: Column of the blocked addresses list holding when the address was blocked.
		self._list.AppendColumn(_("Blocked"), width=self.FromDIP(170))
		# Translators: Column of the blocked addresses list holding the latest attempt from the address.
		self._list.AppendColumn(_("Last attempt"), width=self.FromDIP(170))
		for row in self._rows:
			self._list.Append((row.address, _local_time(row.blocked_at), _local_time(row.last_attempt)))
		self._select(0)

		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Button that lifts the block on the address selected in the blocked addresses list.
		self._unblock_btn = buttons.addButton(self, label=_("&Unblock"))
		self._unblock_btn.Bind(wx.EVT_BUTTON, self._on_unblock)
		self._unblock_btn.Enable(bool(self._rows))
		# Translators: Button that closes the blocked addresses dialog.
		close_btn = buttons.addButton(self, id=wx.ID_CLOSE, label=_("&Close"))
		close_btn.Bind(wx.EVT_BUTTON, lambda evt: self.EndModal(wx.ID_CLOSE))
		helper.addDialogDismissButtons(buttons, separated=True)
		self.SetEscapeId(wx.ID_CLOSE)

		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=10, flag=wx.ALL | wx.EXPAND, proportion=1)
		sizer.Fit(self)
		self.SetSizer(sizer)
		self._list.SetFocus()

	def _select(self, index: int) -> None:
		if not 0 <= index < self._list.GetItemCount():
			return
		self._list.Select(index, on=1)
		self._list.SetItemState(index, wx.LIST_STATE_FOCUSED, wx.LIST_STATE_FOCUSED)
		self._list.EnsureVisible(index)

	def _on_unblock(self, evt: wx.CommandEvent) -> None:
		index = self._list.GetFirstSelected()
		if not self._rows:
			return
		if index < 0:
			index = 0
		row = self._rows.pop(index)
		self._blocks.unblock(row.address)
		self._list.DeleteItem(index)
		self._select(min(index, len(self._rows) - 1))
		if not self._rows:
			# Focus moves before the disable, so it is never left on a disabled button.
			self._list.SetFocus()
			self._unblock_btn.Disable()
		# Translators: Spoken after Unblock lifts the block on an address. {address} is that IP address.
		ui.message(_("Unblocked {address}").format(address=row.address))
