# nvdaMcpBridge views -- AgentMessageDialog: the person answers a question or writes to the agent.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: view; a wx.Dialog: the agent's question as dialog text and a field, quick replies, a message, Cancel.
# BUILT BY: adapters/nvda_message_dialog.py.
# USED BY: that adapter, which shows it modally and reads sent_text once it closes.

from __future__ import annotations

from collections.abc import Sequence

import wx
from gui import guiHelper
from wx.lib.expando import ExpandoTextCtrl

_ENTER_KEYS = (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)


class AgentMessageDialog(wx.Dialog):
	def __init__(
		self,
		parent: wx.Window,
		question: str | None,
		quick_replies: Sequence[str],
		focus_replies: bool,
	) -> None:
		# Translators: Title of the dialog in which the person writes a message to the AI agent.
		super().__init__(parent, title=_("Message to the agent"))
		#: None until Send; stays None on Cancel.
		self.sent_text: str | None = None
		self._focus_replies = focus_replies and bool(quick_replies)

		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# A single-line read-only wx.TextCtrl is skipped by Tab; ExpandoTextCtrl is not.
		self._question: wx.TextCtrl | None = None
		if question is not None:
			# NVDA speaks a static text that labels no control as the dialog's text when the dialog opens.
			spoken = wx.StaticText(self, label=question)
			spoken.Wrap(self.FromDIP(500))
			helper.addItem(spoken)
			self._question = helper.addLabeledControl(
				# Translators: Label of the read-only field holding the question the agent asked.
				_("&Question:"),
				ExpandoTextCtrl,
				style=wx.TE_READONLY,
			)
			self._question.ChangeValue(question)
		self._replies = helper.addLabeledControl(
			# Translators: Label of the list of ready-made replies; Enter sends the selected one.
			_("Quick &replies:"),
			wx.ListBox,
			choices=list(quick_replies),
		)
		if quick_replies:
			self._replies.SetSelection(0)
		self._replies.Bind(wx.EVT_LISTBOX_DCLICK, lambda evt: self._send_selected_reply())
		self._message = helper.addLabeledControl(
			# Translators: Label of the field in which the person types a message to the agent.
			_("&Message:"),
			wx.TextCtrl,
			style=wx.TE_PROCESS_ENTER,
		)
		self._message.Bind(wx.EVT_TEXT_ENTER, self._on_message_enter)

		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Button that closes the message dialog without sending anything to the agent.
		buttons.addButton(self, id=wx.ID_CANCEL, label=_("Cancel"))
		helper.addDialogDismissButtons(buttons, separated=True)
		self.SetEscapeId(wx.ID_CANCEL)
		self.Bind(wx.EVT_CHAR_HOOK, self._on_char_hook)

		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=10, flag=wx.ALL | wx.EXPAND, proportion=1)
		sizer.Fit(self)
		self.SetSizer(sizer)
		self.focus_start()

	def focus_start(self) -> None:
		if self._focus_replies:
			self._replies.SetFocus()
		else:
			self._message.SetFocus()

	def cancel(self) -> None:
		if self.IsModal():
			self.EndModal(wx.ID_CANCEL)

	def _send(self, text: str) -> None:
		self.sent_text = text
		self.EndModal(wx.ID_OK)

	def _send_selected_reply(self) -> None:
		index = self._replies.GetSelection()
		if index != wx.NOT_FOUND:
			self._send(self._replies.GetString(index))

	def _on_message_enter(self, evt: wx.CommandEvent) -> None:
		text = self._message.GetValue().strip()
		if text:
			self._send(text)

	def _on_char_hook(self, evt: wx.KeyEvent) -> None:
		if evt.GetKeyCode() in _ENTER_KEYS and self.FindFocus() is self._replies:
			self._send_selected_reply()
			return
		evt.Skip()
