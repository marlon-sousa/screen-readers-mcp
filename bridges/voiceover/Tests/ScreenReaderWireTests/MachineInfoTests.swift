// Mirrors Sources/ScreenReaderWire/MachineInfo.swift.

import Testing

@testable import ScreenReaderWire

@Suite("MachineInfo")
struct MachineInfoTests {
	@Test("every field is required, and travels under its own name")
	func fieldsTravelByName() throws {
		let machine = MachineInfo(
			platform: .macos, platformVersion: "Version 15.0 (Build 24A335)", language: "pt_BR",
			keyboardLayout: "Brazilian")
		#expect(
			try WireJSON.keys(of: machine) == ["keyboardLayout", "language", "platform", "platformVersion"])
		#expect(try WireJSON.roundTrip(machine) == machine)
	}

	@Test("an empty field is an answer, meaning the bridge cannot tell")
	func emptyFieldsDecode() throws {
		let json = #"{"platform":"macos","platformVersion":"","language":"","keyboardLayout":""}"#
		let machine = try WireJSON.decode(MachineInfo.self, json)
		#expect(machine.language.isEmpty)
		#expect(machine.keyboardLayout.isEmpty)
	}

	@Test("a machine with a field missing is refused rather than defaulted")
	func aMissingFieldIsRefused() {
		#expect(throws: (any Error).self) {
			try WireJSON.decode(MachineInfo.self, #"{"platform":"macos","platformVersion":"15"}"#)
		}
	}
}
