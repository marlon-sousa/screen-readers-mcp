// Hand-written stateful fake for the MachineDescriber port.

import ScreenReaderWire
import VoiceOverBridgeDomain

public final class FakeMachineDescriber: MachineDescriber {
	public var machine: MachineInfo
	public private(set) var reads = 0

	public static let invented = MachineInfo(
		platform: .macos,
		platformVersion: "Version 0.0 (Build fake)",
		language: "pt_BR",
		keyboardLayout: "Invented Layout"
	)

	public init(_ machine: MachineInfo = FakeMachineDescriber.invented) {
		self.machine = machine
	}

	public func describe() -> MachineInfo {
		reads += 1
		return machine
	}
}
