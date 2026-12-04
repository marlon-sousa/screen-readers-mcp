// Mirrors Sources/ScreenReaderWire/Preamble.swift.

import Testing

@testable import ScreenReaderWire

@Suite("preamble")
struct PreambleTests {
	@Test("the password line decodes as a peer sends it")
	func authenticateDecodes() throws {
		let line = try WireJSON.decode(AuthenticateRequest.self, #"{"type":"authenticate","password":"pw"}"#)
		#expect(line == AuthenticateRequest(type: "authenticate", password: "pw"))
	}

	@Test("a refusal carries its reason and its message")
	func refusedDecodes() throws {
		let line = try WireJSON.decode(
			Refused.self,
			#"{"type":"refused","reason":"locked-out","message":"try again at 14:05"}"#
		)
		#expect(line.reason == "locked-out")
		#expect(line.message == "try again at 14:05")
	}

	@Test("every field is required")
	func everyFieldRequired() {
		#expect(throws: (any Error).self) {
			try WireJSON.decode(AuthenticateRequest.self, #"{"type":"authenticate"}"#)
		}
		#expect(throws: (any Error).self) {
			try WireJSON.decode(Authenticated.self, "{}")
		}
		#expect(throws: (any Error).self) {
			try WireJSON.decode(Refused.self, #"{"type":"refused","reason":"locked-out"}"#)
		}
	}
}
