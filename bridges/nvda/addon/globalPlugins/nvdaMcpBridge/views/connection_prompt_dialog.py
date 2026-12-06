# nvdaMcpBridge views -- ConnectionPromptDialog: the person allows or refuses an agent's session.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: view; a wx.Dialog saying who asks, in which mode and as whom, with Allow and Refuse.
# BUILT BY: adapters/nvda_connection_prompt.py.
# USED BY: that adapter, which shows it modally and reads allowed once it closes.

from __future__ import annotations

import api
import eventHandler
import wx
from gui import guiHelper
from NVDAObjects import NVDAObject
from wx.lib.expando import ExpandoTextCtrl

from .. import protocol
from ..adapters.ports.transport import LOCAL_PEER
from ..domain.ports.connection_prompt import ConnectionQuestion

_SETTLE_POLL_MS = 100
_SETTLE_TRIES = 20


def question_text(question: ConnectionQuestion) -> str:
	# Translators: Where the agent asking for a session runs, when it is on the same computer as NVDA.
	where = _("this computer") if question.peer in ("", LOCAL_PEER) else question.peer
	seconds = round(question.seconds)
	if question.mode is protocol.CaptureMode.SILENT:
		if question.persona:
			# Translators: The prompt for a silent session; {where} is "this computer" or an address,
			# {persona} what the agent stands in for, such as "user".
			asking = _("An agent on {where} wants to control NVDA in silent mode, as {persona}.")
		else:
			# Translators: The prompt for a silent session; {where} is "this computer" or an address.
			asking = _("An agent on {where} wants to control NVDA in silent mode.")
		# Translators: What a silent session means for the person, said after the request.
		meaning = _(
			"While the session lasts you will not hear NVDA. "
			"NVDA+control+shift+a, then P, ends it at any time."
		)
	else:
		if question.persona:
			# Translators: The prompt for a live session; {where} is "this computer" or an address,
			# {persona} what the agent stands in for, such as "user".
			asking = _("An agent on {where} wants to control NVDA in live mode, as {persona}.")
		else:
			# Translators: The prompt for a live session; {where} is "this computer" or an address.
			asking = _("An agent on {where} wants to control NVDA in live mode.")
		# Translators: What a live session means for the person, said after the request.
		meaning = _("NVDA keeps speaking while the agent works.")
	# Translators: The end of the prompt; {seconds} is how long the person has to answer.
	ending = _("Allow it? If nobody answers within {seconds} seconds, the session is refused.")
	return " ".join(
		(asking.format(where=where, persona=question.persona), meaning, ending.format(seconds=seconds))
	)


class ConnectionPromptDialog(wx.Dialog):
	def __init__(self, parent: wx.Window, question: ConnectionQuestion) -> None:
		# Translators: Title of the dialog asking the person whether an agent may start a session.
		super().__init__(parent, title=_("NVDA MCP Bridge: allow this session?"))
		self.allowed = False

		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Label of the read-only field holding the question, where focus starts.
		request = helper.addLabeledControl(
			_("Request:"),
			ExpandoTextCtrl,
			value=question_text(question),
			style=wx.TE_READONLY,
			size=(self.FromDIP(500), -1),
		)

		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Button that lets the agent's session start.
		allow = buttons.addButton(self, id=wx.ID_OK, label=_("&Allow"))
		# Translators: Button that refuses the agent's session.
		refuse = buttons.addButton(self, id=wx.ID_CANCEL, label=_("&Refuse"))
		helper.addDialogDismissButtons(buttons, separated=True)
		self.SetEscapeId(wx.ID_CANCEL)
		allow.Bind(wx.EVT_BUTTON, self._on_allow)

		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=10, flag=wx.ALL | wx.EXPAND, proportion=1)
		sizer.Fit(self)
		self.SetSizer(sizer)
		# A key already on its way when the dialog takes the foreground must press no button.
		refuse.SetDefault()
		self._request = request
		request.SetFocus()
		self.Bind(wx.EVT_ACTIVATE, self._on_activate)

	def cancel(self) -> None:
		if self.IsModal():
			self.EndModal(wx.ID_CANCEL)

	def _on_activate(self, evt: wx.ActivateEvent) -> None:
		if evt.GetActive():
			wx.CallAfter(self._focus_request)
		evt.Skip()

	def _focus_request(self) -> None:
		if self and self.IsModal():
			self._request.SetFocus()
			self._correct_nvda_focus(_SETTLE_TRIES)

	def _correct_nvda_focus(self, tries: int) -> None:
		# NVDA 2026.3 drops the focus event Windows fires while Alt+Tab's switcher still holds the
		# foreground, and then reports the dialog itself although the field has the keyboard focus.
		if not self or not self.IsModal() or not self.IsActive():
			return
		handle = getattr(api.getFocusObject(), "windowHandle", None)
		if handle == self.GetHandle():
			if wx.Window.FindFocus() is self._request:
				eventHandler.queueEvent("gainFocus", NVDAObject.objectWithFocus())
		elif handle != self._request.GetHandle() and tries > 1:
			wx.CallLater(_SETTLE_POLL_MS, self._correct_nvda_focus, tries - 1)

	def _on_allow(self, evt: wx.CommandEvent) -> None:
		self.allowed = True
		self.EndModal(wx.ID_OK)
