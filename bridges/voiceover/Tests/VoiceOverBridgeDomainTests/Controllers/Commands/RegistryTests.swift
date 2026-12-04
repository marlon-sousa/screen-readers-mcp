// Mirrors Sources/VoiceOverBridgeDomain/Controllers/Commands/Registry.swift.

import Fakes
import ScreenReaderWire
import Testing

@testable import VoiceOverBridgeDomain

@Suite("Registry")
struct RegistryTests {
	private func registry() -> [String: any CommandHandler] {
		Registry.build(
			factory: FakeAdapterFactory(), readerVersion: "macOS 15.0.0", bridgeVersion: "1.2.3"
		)
	}

	@Test("a session's four, `speech`'s five, input's two, focus, `interact`'s three, guidance")
	func theCommandSet() {
		#expect(
			Set(registry().keys) == [
				"hello", "ping", "echo", "bye",
				"getSpeech", "getLastSpeech", "getNextSpeechIndex",
				"waitForSpeech", "waitForSpeechToFinish",
				"pressGesture", "typeText", "getFocusInfo",
				"announce", "askUser", "waitForUserReply",
				"getGuidance",
			])
	}

	@Test("every key is a command the contract defines -- no invented names")
	func everyKeyIsInTheContract() {
		for name in registry().keys {
			#expect(Command(rawValue: name) != nil, "\(name) is not a command in the contract")
		}
	}

	@Test("it lists seven features, the ones the reader has, each once")
	func featuresDescribeWhatWorks() {
		#expect(
			Registry.features == [
				.inputKeys, .inputText, .interactAnnounce, .interactAsk, .querySpeech, .queryFocus,
				.queryGuidance,
			])
		#expect(Set(Registry.features).count == Registry.features.count)
		#expect(Registry.features.allSatisfy { $0.isKnown })
	}

	@Test("every command a listed feature promises has a handler, and nothing is served unlisted")
	func theFeatureAndItsHandlersAgree() {
		let promised: [Feature: [String]] = [
			.querySpeech: [
				"getSpeech", "getLastSpeech", "getNextSpeechIndex",
				"waitForSpeech", "waitForSpeechToFinish",
			],
			.inputKeys: ["pressGesture"],
			.inputText: ["typeText"],
			.queryFocus: ["getFocusInfo"],
			.interactAnnounce: ["announce"],
			.interactAsk: ["askUser", "waitForUserReply"],
			.queryGuidance: ["getGuidance"],
		]
		let served = registry()
		for (feature, commands) in promised {
			#expect(Registry.features.contains(feature))
			for command in commands {
				#expect(
					served[command] != nil,
					"`\(feature.rawValue)` promises \(command) and nothing serves it")
			}
		}
		#expect(Set(Registry.features) == Set(promised.keys))
		let lifecycle: Set<String> = ["hello", "ping", "echo", "bye"]
		let promisedCommands = Set(promised.values.flatMap { $0 })
		#expect(Set(served.keys).subtracting(lifecycle) == promisedCommands)
	}

	@Test("this reader's name picks `vo` as its own spelling of the screen reader's key")
	func theReaderNameMatchesTheNotation() {
		#expect(Registry.reader(version: "x").name == Keystroke.readerName)
		#expect(Keystroke.readerKeyAlias == "vo")
	}

	@Test("hello is the only command legal before the handshake")
	func onlyHelloIsAvailableBeforeHello() {
		let available = registry().filter { $0.value.availableBeforeHello }.keys
		#expect(Set(available) == ["hello"])
	}

	@Test("ping is the only command that does not reset the inactivity watchdog")
	func onlyPingSkipsInactivity() {
		let passive = registry().filter { !$0.value.resetsInactivity }.keys
		#expect(Set(passive) == ["ping"])
	}

	@Test("the two input commands and `askUser` are the ones that move the user's machine")
	func exactlyTheInputCommandsMutateTheReader() {
		let mutating = registry().filter { $0.value.mutatesReader }.keys
		#expect(Set(mutating) == ["pressGesture", "typeText", "askUser"])
	}

	@Test("the reader identity is the one protocol.md's endpoint convention is built from")
	func readerIdentity() {
		let reader = Registry.reader(version: "macOS 15.0.0")
		#expect(reader.name == "voiceover")
		#expect(reader.version == "macOS 15.0.0")
		#expect(defaultEndpointName == reader.name + "McpBridge")
	}
}
