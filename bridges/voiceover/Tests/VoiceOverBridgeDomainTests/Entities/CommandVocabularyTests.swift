// Mirrors Sources/VoiceOverBridgeDomain/Entities/CommandVocabulary.swift.

import Testing

@testable import VoiceOverBridgeDomain

@Suite("CommandVocabulary")
struct CommandVocabularyTests {
	private func classify(_ gesture: String, _ setting: ModifierSetting = .controlOption) throws -> Keystroke {
		try CommandVocabulary.classify(gesture, readerModifier: setting)
	}

	/// The refusal `gesture` earns, or nil when it is accepted.
	private func refusal(_ gesture: String, _ setting: ModifierSetting = .controlOption) -> GestureIdRefused? {
		do {
			_ = try classify(gesture, setting)
			return nil
		} catch let refused as GestureIdRefused {
			return refused
		} catch {
			Issue.record("unexpected error for '\(gesture)': \(error)")
			return nil
		}
	}

	@Test("AN ENGLISH COMMAND NAME IS REFUSED, AND THE REFUSAL TEACHES THE ROUTE")
	func aCommandNameIsRefused() throws {
		for name in ["go to desktop", "describe item in voiceover cursor", "toggle single-key quick nav on or off"] {
			let refused = try #require(refusal(name))
			#expect(refused.gesture == name)
			#expect(refused.refusal == .malformed)
			#expect(refused.description.contains("sr+m"))
			#expect(refused.description.contains("Commands menu"))
		}
	}

	@Test("A LONE KEY IS A KEYSTROKE, with no prefix")
	func aLoneKeyIsAccepted() throws {
		#expect(try classify("h") == Keystroke(modifiers: [], keys: [.character("h")]))
		#expect(try classify("return") == Keystroke(modifiers: [], keys: [.named(.returnKey)]))
	}

	@Test("A `kb:` PREFIX IS REFUSED, and names the id to write instead")
	func theSourcePrefixIsRefused() throws {
		let refused = try #require(refusal("kb:h"))
		#expect(refused.refusal == .sourcePrefix)
		#expect(refused.gesture == "kb:h")
		#expect(refused.description.contains("write 'h'"))
		#expect(refusal("kb:leftArrow+rightArrow")?.description.contains("write 'leftArrow+rightArrow'") == true)
	}

	@Test("`sr+m` and `vo+m` are one keystroke, classified by the `+` like every other one")
	func theReaderKeyIsAKeystroke() throws {
		let expected = Keystroke(
			modifiers: [.control, .option], keys: [.character("m")], holdsReaderModifier: true)
		#expect(try classify("sr+m") == expected)
		#expect(try classify("vo+m") == expected)
	}

	@Test("a refusal keeps the parse's reason and the id the agent sent")
	func malformedKeystrokesCarryTheirReason() throws {
		let refused = try #require(refusal("l+command"))
		#expect(refused.gesture == "l+command")
		#expect(refused.refusal == .modifierAfterKey)
		#expect(refused.description.hasPrefix("'l+command': "))
	}

	@Test("an empty id is refused, as malformed")
	func emptyIsRefused() {
		#expect(refusal("")?.refusal == .malformed)
		#expect(refusal("   ")?.refusal == .malformed)
	}

	@Test("A REFUSED `sr` IS REPORTED AGAINST THE ID THE AGENT SENT")
	func theRefusalQuotesTheIdSent() throws {
		let refused = try #require(refusal("vo+m", .capsLock))
		#expect(refused.gesture == "vo+m")
		#expect(refused.refusal == .readerKeyUnresolved)
		#expect(refused.description.contains("Caps Lock"))
	}

	@Test("`identifier` is what the bridge UNDERSTOOD, and it is accepted if sent back in")
	func theIdentifierRoundTrips() throws {
		#expect(CommandVocabulary.identifier(for: try classify("Command+L")) == "command+l")
		#expect(CommandVocabulary.identifier(for: try classify("sr+m")) == "control+option+m")
		#expect(CommandVocabulary.identifier(for: try classify("H")) == "h")
		for id in ["h", "command+l", "down", "shift+command+4", "leftArrow+rightArrow", "sr+f7", "cmd+plus"] {
			let spelled = CommandVocabulary.identifier(for: try classify(id))
			#expect(!spelled.contains(":"))
			#expect(CommandVocabulary.identifier(for: try classify(spelled)) == spelled, "\(id)")
		}
	}

	@Test("the Commands-menu route is written in the notation this bridge accepts")
	func theRouteIsInTheNotation() throws {
		#expect(CommandVocabulary.commandsMenuRoute.contains("\"sr+h\""))
		#expect(try classify("sr+h").keys == [.character("h")])
		#expect(try classify("return").keys == [.named(.returnKey)])
	}
}
