# nvdaMcpBridge adapters -- NvdaAddonInstaller: NVDA's own add-on installation.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing AddonInstaller with gui.addonGui.handleRemoteAddonInstall.
# BUILT BY: plugin.py.
# USED BY: domain/controllers/update_check.py.
# handleRemoteAddonInstall is what opening a .nvda-addon file runs in NVDA 2026.1: it refuses in the Windows
# Store build, asks the person to confirm, and offers the restart.

from __future__ import annotations

import wx

from ..domain.ports.addon_installer import AddonInstaller


class NvdaAddonInstaller(AddonInstaller):
	def install(self, path: str) -> None:
		from gui import addonGui

		wx.CallAfter(addonGui.handleRemoteAddonInstall, path)
