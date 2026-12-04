# nvdaMcpBridge domain -- the MachineDescriber port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: domain port, describing the machine the reader runs on.
# USED BY: HelloHandler, once per hello, because the keyboard layout can change between sessions.
# IMPLEMENTED BY: adapters/nvda_machine_describer.py; tests/fakes/machine_describer.py.

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
	from ...protocol import MachineInfo


class MachineDescriber(ABC):
	@abstractmethod
	def describe(self) -> MachineInfo:
		"""Never raises; a field that cannot be read is the empty string."""
