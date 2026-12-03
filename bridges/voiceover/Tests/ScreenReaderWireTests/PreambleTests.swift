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
			#"{"type":"refused","reason":"busy","message":"held by 192.168.1.20"}"#
		)
		#expect(line.reason == "busy")
		#expect(line.message == "held by 192.168.1.20")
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
			try WireJSON.decode(Refused.self, #"{"type":"refused","reason":"busy"}"#)
		}
	}
}
