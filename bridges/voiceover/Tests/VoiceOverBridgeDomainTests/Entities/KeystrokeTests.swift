// Mirrors Sources/VoiceOverBridgeDomain/Entities/Keystroke.swift.

import ScreenReaderWire
import Testing

@testable import VoiceOverBridgeDomain

@Suite("Keystroke")
struct KeystrokeTests {
	private func parse(_ id: String, _ setting: ModifierSetting = .controlOption) throws -> Keystroke {
		try Keystroke.parse(id, readerModifier: setting)
	}

	/// The refusal `id` earns, or nil when it parses.
	private func refusal(
		_ id: String, _ setting: ModifierSetting = .controlOption
	) -> KeystrokeMalformed? {
		do {
			_ = try parse(id, setting)
			return nil
		} catch let malformed as KeystrokeMalformed {
			return malformed
		} catch {
			Issue.record("unexpected error for '\(id)': \(error)")
			return nil
		}
	}

	@Test("the plainest chord there is")
	func commandL() throws {
		let keystroke = try parse("command+l")
		#expect(keystroke.modifiers == [.command])
		#expect(keystroke.keys == [.character("l")])
	}

	@Test("all five macOS modifiers are known, including fn")
	func everyModifier() throws {
		let keystroke = try parse("fn+control+option+shift+command+t")
		#expect(keystroke.modifiers == [.fn, .control, .option, .shift, .command])
		#expect(keystroke.keys == [.character("t")])
	}

	@Test("the spellings Mac documentation uses are synonyms, each naming one key")
	func macSynonyms() throws {
		#expect(try parse("cmd+l") == parse("command+l"))
		#expect(try parse("alt+t") == parse("option+t"))
		#expect(try parse("ctrl+a") == parse("control+a"))
		#expect(try parse("command+enter").keys == [.named(.returnKey)])
		#expect(try parse("command+return").keys == [.named(.returnKey)])
		#expect(try parse("command+esc").keys == [.named(.escape)])
		#expect(try parse("command+left").keys == [.named(.leftArrow)])
		#expect(try parse("command+down").keys == [.named(.downArrow)])
	}

	@Test("case is not significant")
	func caseIsIgnored() throws {
		#expect(try parse("Command+L") == parse("command+l"))
		#expect(try parse("CONTROL+Option+Space") == parse("control+option+space"))
		#expect(try parse("SR+M") == parse("sr+m"))
	}

	@Test("`sr` IS THE SCREEN READER'S KEY, resolved from what this machine is set to")
	func srResolvesFromTheMachine() throws {
		#expect(
			try parse("sr+m")
				== Keystroke(
					modifiers: [.control, .option], keys: [.character("m")], holdsReaderModifier: true))
		#expect(try parse("sr+m", .controlOptionOrCapsLock) == parse("sr+m"))
	}

	@Test("`vo` is VoiceOver's own spelling of it, and means exactly the same keys")
	func voIsThisReadersAlias() throws {
		#expect(try parse("vo+m") == parse("sr+m"))
		#expect(try parse("VO+shift+w") == parse("sr+shift+w"))
	}

	@Test("WHAT IT REPORTS IS THE RESOLVED KEYS, not the symbol it was handed")
	func describedReportsTheResolution() throws {
		#expect(try parse("sr+m").described == "control+option+m")
		#expect(try parse("vo+f7").described == "control+option+f7")
	}

	@Test("`delete` IS THE KEY APPLE CALLS DELETE, which erases backward; forward delete has its own name")
	func deleteFollowsTheMac() throws {
		#expect(try parse("delete").keys == [.named(.delete)])
		#expect(try parse("option+delete").keys == [.named(.delete)])
		#expect(try parse("forwardDelete").keys == [.named(.forwardDelete)])
		#expect(try parse("delete") != parse("forwardDelete"))
	}

	@Test("`backspace` is Windows' name for that key, and the refusal names the Mac's")
	func backspaceIsRefusedNamingDelete() throws {
		let refused = try #require(refusal("command+backspace"))
		#expect(refused.refusal == .notOnPlatform)
		#expect(refused.reason.contains("'delete'"))
	}

	@Test("the numeric keypad has a name for every key")
	func keypadKeys() throws {
		for digit in 0...9 {
			#expect(try parse("numpad\(digit)").keys.count == 1)
		}
		#expect(try parse("numpad5").keys == [.named(.numpad5)])
		#expect(try parse("NumpadEnter").keys == [.named(.numpadEnter)])
		#expect(try parse("numpadplus").keys == [.named(.numpadPlus)])
		#expect(try parse("numpadMinus").keys == [.named(.numpadMinus)])
		#expect(try parse("numpadMultiply").keys == [.named(.numpadMultiply)])
		#expect(try parse("numpadDivide").keys == [.named(.numpadDivide)])
		#expect(try parse("numpadDecimal").keys == [.named(.numpadDecimal)])
	}

	@Test("f1 through f20, and f21 is a key macOS does not have")
	func functionKeys() throws {
		#expect(try parse("command+f1").keys == [.named(.f1)])
		#expect(try parse("control+F20").keys == [.named(.f20)])
		#expect(refusal("f21")?.refusal == .notOnPlatform)
		#expect(refusal("f21")?.reason.contains("does not exist on macOS") == true)
		#expect(refusal("f0")?.refusal == .unknownName)
	}

	@Test("EVERY NAME IN THE macOS TABLE IS A KEY THIS BRIDGE CAN PRESS, and there are no others")
	func theTableAndTheKeysAgree() throws {
		#expect(Set(Keystroke.NamedKey.allCases.map(\.rawValue)) == Set(KeyNotation.macos.keys.values))
		#expect(Set(Keystroke.Modifier.allCases.map(\.rawValue)) == Set(KeyNotation.macos.modifiers.values))
		for (spelling, name) in KeyNotation.macos.keys {
			let named = try #require(Keystroke.NamedKey(rawValue: name))
			#expect(try parse(spelling).keys == [.named(named)], "\(spelling)")
		}
	}

	@Test("`plus` is the + key, because + joins the keys pressed together")
	func plusIsThePlusKey() throws {
		#expect(try parse("plus").keys == [.character("+")])
		#expect(try parse("command+plus").described == "command+plus")
		#expect(try parse(parse("command+plus").described) == parse("command+plus"))
	}

	@Test("A LONE KEY IS A KEYSTROKE, with no prefix")
	func aLoneKeyParses() throws {
		#expect(try parse("h") == Keystroke(modifiers: [], keys: [.character("h")]))
		#expect(try parse("return") == Keystroke(modifiers: [], keys: [.named(.returnKey)]))
		#expect(try parse("F5") == Keystroke(modifiers: [], keys: [.named(.f5)]))
	}

	@Test("modifiers on their own are pressed and released, as the contract allows")
	func modifiersAlone() throws {
		#expect(try parse("command") == Keystroke(modifiers: [.command], keys: []))
		#expect(
			try parse("sr")
				== Keystroke(modifiers: [.control, .option], keys: [], holdsReaderModifier: true))
	}

	@Test("TWO ORDINARY KEYS HELD TOGETHER, which is how Quick Nav is toggled, in the order written")
	func twoKeysTogether() throws {
		let quickNav = try parse("leftArrow+rightArrow")
		#expect(quickNav.modifiers.isEmpty)
		#expect(quickNav.keys == [.named(.leftArrow), .named(.rightArrow)])
		#expect(try parse("rightArrow+leftArrow") != quickNav)
		#expect(try parse("a+b+c").keys == [.character("a"), .character("b"), .character("c")])
	}

	@Test("`described` is one spelling, and parsing it gives the same keystroke back")
	func describedRoundTrips() throws {
		for id in [
			"command+l", "Shift+Command+4", "control+option+space", "command+RETURN", "fn+f5", "h",
			"downarrow", "sr+m", "leftArrow+rightArrow", "numpad7", "option+delete", "command+plus", "sr",
		] {
			let keystroke = try parse(id)
			#expect(try parse(keystroke.described) == keystroke, "\(id)")
		}
	}

	@Test("`described` writes the modifiers in one order and the table's canonical names")
	func describedIsCanonical() throws {
		#expect(try parse("command+shift+4").described == "shift+command+4")
		#expect(try parse("option+control+space").described == "control+option+space")
		#expect(try parse("cmd+enter").described == "command+return")
		#expect(try parse("alt+left").described == "option+leftArrow")
	}

	@Test("A `kb:` PREFIX IS REFUSED, and the refusal says what to write instead")
	func theSourcePrefixIsRefused() throws {
		let bare = try #require(refusal("kb:h"))
		#expect(bare.refusal == .sourcePrefix)
		#expect(bare.reason.contains("write 'h'"))
		#expect(refusal("kb:command+l")?.reason.contains("write 'command+l'") == true)
		#expect(refusal("kb(laptop):h")?.refusal == .sourcePrefix)
		#expect(refusal("command+kb:h")?.refusal == .sourcePrefix)
	}

	@Test("A MODIFIER AFTER A KEY IS A NAMED FAILURE, not a reordering")
	func aModifierAfterAKeyIsRefused() throws {
		for id in ["l+command", "m+sr", "leftArrow+command+rightArrow"] {
			let refused = try #require(refusal(id))
			#expect(refused.refusal == .modifierAfterKey, "\(id)")
			#expect(refused.reason.contains("modifiers come before keys"))
		}
	}

	@Test("a name written twice is refused, whatever spelling the second time")
	func repeatsAreRefused() {
		for id in ["command+command", "control+ctrl", "sr+vo+m", "a+A", "option+alt+l"] {
			#expect(refusal(id)?.refusal == .repeated, "\(id)")
		}
	}

	@Test("ANOTHER READER'S KEY IS REFUSED, naming this one's two spellings")
	func anotherReadersKeyIsRefused() throws {
		for id in ["nvda+f7", "NVDA+f7"] {
			let refused = try #require(refusal(id))
			#expect(refused.refusal == .otherReader)
			#expect(refused.reason.contains("'sr' or 'vo'"))
		}
	}

	@Test("A WINDOWS NAME IS NOT TRANSLATED: the refusal lists the macOS modifiers")
	func windowsNamesAreRefused() throws {
		let windows = try #require(refusal("windows+d"))
		#expect(windows.refusal == .notOnPlatform)
		#expect(windows.reason.contains("command, control, fn, option, shift"))
		#expect(refusal("win+d")?.refusal == .notOnPlatform)
		for id in ["insert", "control+insert", "applications", "printScreen"] {
			let refused = try #require(refusal(id))
			#expect(refused.refusal == .notOnPlatform, "\(id)")
			#expect(refused.reason.contains("does not exist on macOS"))
		}
	}

	@Test("a name in no table is refused, with the nearest names")
	func unknownNamesAreRefused() throws {
		let typo = try #require(refusal("leftarow+rightArrow"))
		#expect(typo.refusal == .unknownName)
		#expect(typo.reason.contains("leftArrow"))
		for id in ["meta+l", "heading", "command+ll"] {
			#expect(refusal(id)?.refusal == .unknownName, "\(id)")
		}
		#expect(Keystroke.nearestNames(to: "pagedwn").first == "pageDown")
		#expect(Keystroke.nearestNames(to: "f0").count <= 3)
		#expect(Keystroke.nearestNames(to: "zzzzzz").isEmpty)
	}

	@Test("VoiceOver's own VO-D shorthand is refused, and the refusal names the rewrite")
	func theHyphenShorthandIsRefused() throws {
		let refused = try #require(refusal("VO-D"))
		#expect(refused.refusal == .unknownName)
		#expect(refused.reason.contains("vo+d"))
	}

	@Test("a missing key, a space or nothing at all is malformed")
	func malformedIds() throws {
		for id in ["command+", "+l", "command++l"] {
			let refused = try #require(refusal(id))
			#expect(refused.refusal == .malformed, "\(id)")
			#expect(refused.reason.contains("'plus'"))
		}
		for id in ["", " command+l", "command +l", "go to desktop"] {
			#expect(refusal(id)?.refusal == .malformed, "\(id)")
		}
	}

	@Test("every refusal quotes the id it was handed")
	func theRefusalQuotesTheId() throws {
		let refused = try #require(refusal("Command+Insert"))
		#expect(refused.id == "Command+Insert")
		#expect(refused.description.hasPrefix("'Command+Insert': "))
	}

	@Test("A CAPS LOCK MACHINE IS A NAMED FAILURE, and says what is NOT the answer")
	func capsLockIsRefused() throws {
		for id in ["sr+m", "vo+m"] {
			let refused = try #require(refusal(id, .capsLock))
			#expect(refused.refusal == .readerKeyUnresolved)
			#expect(refused.reason.contains("Caps Lock"))
			#expect(refused.reason.contains("not a substitute"))
		}
	}

	@Test("a machine that would not say is refused too -- `unknown` is not a default")
	func unknownIsRefused() throws {
		let refused = try #require(refusal("sr+m", .unknown))
		#expect(refused.refusal == .readerKeyUnresolved)
		#expect(refused.reason.contains("could not be read"))
		#expect(refused.reason.contains("will not guess"))
	}

	@Test("a machine that cannot resolve `sr` still presses everything else")
	func otherKeystrokesAreUnaffected() throws {
		#expect(try parse("command+l", .capsLock) == Keystroke(modifiers: [.command], keys: [.character("l")]))
		#expect(try parse("command+l", .unknown) == Keystroke(modifiers: [.command], keys: [.character("l")]))
	}

	@Test("AN ORDINARY CHORD IS NOT THE READER'S, whatever modifiers it holds")
	func applicationChordsAreNotTheReaders() throws {
		for id in ["command+k", "command+shift+a", "control+a", "option+b", "h", "shift+tab"] {
			#expect(try parse(id).holdsReaderModifier == false, "\(id) is not aimed at the reader")
		}
	}

	@Test("A CHORD HOLDING THE READER'S OWN MODIFIER IS, however it was spelled")
	func readerChordsAreTheReaders() throws {
		for id in ["sr+m", "vo+m", "control+option+m", "sr+shift+q", "sr+command+h"] {
			#expect(try parse(id).holdsReaderModifier == true, "\(id) is aimed at the reader")
		}
	}

	@Test("ON A MACHINE THAT DOES NOT SAY, NOTHING IS THE READER'S")
	func anUnreadableModifierClaimsNothing() throws {
		for setting in [ModifierSetting.capsLock, .unknown] {
			#expect(try parse("control+option+m", setting).holdsReaderModifier == false)
		}
	}
}
