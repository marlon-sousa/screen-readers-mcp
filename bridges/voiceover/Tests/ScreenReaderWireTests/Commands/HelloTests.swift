// Mirrors Sources/ScreenReaderWire/Commands/Hello.swift.

import Testing

@testable import ScreenReaderWire

@Suite("hello")
struct HelloTests {
	@Test("the minimum handshake a peer can send is a mode and a version")
	func minimalParams() throws {
		let params = try WireJSON.decode(HelloParams.self, #"{"mode":"silent","protocolVersion":1}"#)
		#expect(params.mode == .silent)
		#expect(params.protocolVersion == ProtocolVersion.current)
		#expect(params.logLevel == nil)
		#expect(params.normalize == nil)
		#expect(params.persona.isEmpty)
	}

	@Test("`normalize` unset is not `normalize` false -- it means the mode's own default")
	func normalizeIsThreeValued() throws {
		let unset = try WireJSON.decode(HelloParams.self, #"{"mode":"live","protocolVersion":1}"#)
		let refused = try WireJSON.decode(HelloParams.self, #"{"mode":"live","protocolVersion":1,"normalize":false}"#)
		#expect(unset.normalize == nil)
		#expect(refused.normalize == false)
	}

	@Test("a handshake without a version is refused rather than defaulted")
	func versionIsRequired() {
		#expect(throws: (any Error).self) {
			try WireJSON.decode(HelloParams.self, #"{"mode":"silent"}"#)
		}
	}

	private static let machineJSON =
		#"{"platform":"macos","platformVersion":"Version 15.0","language":"pt_BR","keyboardLayout":"Brazilian"}"#

	@Test("the result a bridge with no guidance and no silence cap sends still decodes")
	func minimalResult() throws {
		let json = """
		{"protocolVersion":1,"reader":{"name":"VoiceOver","version":"15.0"},"machine":\(Self.machineJSON),\
		"features":["query.speech"],"mode":"silent","synth":"Capture Voice","logPath":"/tmp/session.log"}
		"""
		let result = try WireJSON.decode(HelloResult.self, json)
		#expect(result.reader == ReaderInfo(name: "VoiceOver", version: "15.0"))
		#expect(result.machine.platform == .macos)
		#expect(result.machine.language == "pt_BR")
		#expect(result.features == [.querySpeech])
		#expect(result.bridgeVersion == "unknown")
		#expect(result.guidance == nil)
		#expect(result.silenceCap == nil)
		#expect(result.attended == nil)
		#expect(result.normalized.isEmpty)
	}

	@Test("a feature and a platform this build has never heard of survive the handshake")
	func unknownFeatureDoesNotBreakTheHandshake() throws {
		let json = """
		{"protocolVersion":1,"reader":{"name":"TalkBack","version":"16"},\
		"machine":{"platform":"android","platformVersion":"16","language":"en_US","keyboardLayout":""},\
		"features":["query.speech","input.touch"],"mode":"live","synth":"Google","logPath":"/sdcard/log.txt"}
		"""
		let result = try WireJSON.decode(HelloResult.self, json)
		#expect(result.features.count == 2)
		#expect(result.features.contains(Feature(rawValue: "input.touch")))
		#expect(result.machine.platform == Platform(rawValue: "android"))
	}

	@Test("a result with no machine is refused: the field is required")
	func machineIsRequired() {
		let json = """
		{"protocolVersion":1,"reader":{"name":"VoiceOver","version":"15.0"},"features":[],\
		"mode":"silent","synth":"Capture Voice","logPath":"/tmp/session.log"}
		"""
		#expect(throws: (any Error).self) {
			try WireJSON.decode(HelloResult.self, json)
		}
	}

	@Test("a full result round-trips, silence cap and normalizations included")
	func fullResultRoundTrips() throws {
		let result = HelloResult(
			protocolVersion: ProtocolVersion.current,
			reader: ReaderInfo(name: "VoiceOver", version: "15.0"),
			machine: MachineInfo(
				platform: .macos, platformVersion: "Version 15.0", language: "pt_BR",
				keyboardLayout: "Brazilian"),
			features: [
				.inputKeys, .inputText, .interactAnnounce, .interactAsk, .querySpeech, .queryFocus,
				.queryGuidance,
			],
			mode: .silent,
			synth: "Capture Voice",
			logPath: "/tmp/session.log",
			bridgeVersion: "0.1.0",
			guidance: GetGuidanceResult(persona: "tester", recognised: true, text: "read this"),
			silenceCap: SilenceCapInfo(enabled: true, warnAfterSeconds: 30, liftAfterSeconds: 120),
			attended: true,
			normalized: [
				NormalizedSetting(keyPath: ["speech", "rate"], previous: .int(60), current: .int(50), why: "steadier")
			]
		)
		#expect(try WireJSON.roundTrip(result) == result)
	}

	@Test("a normalized setting carries whatever the reader's own value was")
	func normalizedValuesAreOpen() throws {
		let json = """
		{"keyPath":["a","b"],"previous":{"nested":[1,null]},"current":"plain","why":"because"}
		"""
		let setting = try WireJSON.decode(NormalizedSetting.self, json)
		#expect(setting.previous == .object(["nested": .array([.int(1), .null])]))
		#expect(setting.current == .string("plain"))
	}
}
