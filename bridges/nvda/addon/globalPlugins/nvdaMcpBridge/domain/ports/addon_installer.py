# nvdaMcpBridge domain -- the AddonInstaller port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: domain port, handing an add-on package to the screen reader's own installer.
# IMPLEMENTED BY: adapters/nvda_addon_installer.py; tests/fakes/addon_installer.py.
# USED BY: domain/controllers/update_check.py.

from __future__ import annotations

from abc import ABC, abstractmethod


class AddonInstaller(ABC):
	@abstractmethod
	def install(self, path: str) -> None:
		"""Returns at once; the installer asks the person to confirm and to restart, on its own thread."""
