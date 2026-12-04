# nvdaMcpBridge tests -- FakeMachineDescriber, standing in for the MachineDescriber port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge import protocol
from nvdaMcpBridge.domain.ports.machine_describer import MachineDescriber

#: Deliberately not this machine's, so finding it in a result proves the value travelled.
FAKE_MACHINE = protocol.MachineInfo(
	platform=protocol.Platform.WINDOWS,
	platformVersion="Windows 11 24H2 (10.0.26100.1)",
	language="pt_BR",
	keyboardLayout="Portuguese (Brazil ABNT2)",
)


class FakeMachineDescriber(MachineDescriber):
	def __init__(self, machine: protocol.MachineInfo = FAKE_MACHINE) -> None:
		self.machine = machine
		self.calls = 0

	def describe(self) -> protocol.MachineInfo:
		self.calls += 1
		return self.machine
