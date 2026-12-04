// Mirrors Sources/ScreenReaderWire/Platform.swift.

import Testing

@testable import ScreenReaderWire

@Suite("Platform")
struct PlatformTests {
	@Test("a platform travels as a bare string")
	func encodesAsAString() throws {
		#expect(try WireJSON.encoded(Platform.macos) == .string("macos"))
		#expect(try WireJSON.encoded(Platform.windows) == .string("windows"))
	}

	@Test("a platform this build has never heard of decodes, and is reported as sent")
	func unknownPlatformIsKept() throws {
		#expect(try WireJSON.decode(Platform.self, #""linux""#) == Platform(rawValue: "linux"))
	}
}
