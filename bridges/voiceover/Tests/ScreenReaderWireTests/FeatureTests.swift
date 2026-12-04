// Mirrors Sources/ScreenReaderWire/Feature.swift.

import Testing

@testable import ScreenReaderWire

@Suite("Feature")
struct FeatureTests {
	@Test("a feature travels as a bare string, not as an object")
	func encodesAsAString() throws {
		#expect(try WireJSON.encoded(Feature.querySpeech) == .string("query.speech"))
	}

	@Test("a feature a newer peer invented decodes, and is retained verbatim")
	func unknownFeatureIsKept() throws {
		let listed = try WireJSON.decode([Feature].self, #"["query.speech","input.keys.hold"]"#)
		#expect(listed == [.querySpeech, Feature(rawValue: "input.keys.hold")])
		#expect(listed[1].rawValue == "input.keys.hold")
	}

	@Test("but it is not pretended to be known")
	func unknownFeatureIsNotKnown() {
		#expect(Feature.querySpeech.isKnown)
		#expect(!Feature(rawValue: "input.keys.hold").isKnown)
	}

	@Test("the known vocabulary is the contract's sixteen, every name a group, a dot and a feature")
	func knownVocabulary() {
		#expect(Feature.known.count == 16)
		for feature in Feature.known {
			let parts = feature.rawValue.split(separator: ".")
			#expect(parts.count == 2, "\(feature.rawValue)")
			#expect(
				["input", "interact", "query", "controlScreenReader"].contains(String(parts[0])),
				"\(feature.rawValue)")
		}
	}

	@Test("this bridge's seven are all known ones")
	func voiceOverSetIsWithinTheVocabulary() {
		let voiceOver: Set<Feature> = [
			.inputKeys, .inputText, .interactAnnounce, .interactAsk, .querySpeech, .queryFocus,
			.queryGuidance,
		]
		#expect(voiceOver.isSubset(of: Feature.known))
	}
}
