# nvdaMcpBridge tests -- FakeAddonInstaller, standing in for the AddonInstaller port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.domain.ports.addon_installer import AddonInstaller


class FakeAddonInstaller(AddonInstaller):
	def __init__(self) -> None:
		self.installed: list[str] = []

	def install(self, path: str) -> None:
		self.installed.append(path)
