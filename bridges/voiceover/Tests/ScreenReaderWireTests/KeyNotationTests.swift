// Mirrors Sources/ScreenReaderWire/KeyNotation.swift.

import Testing

@testable import ScreenReaderWire

@Suite("KeyNotation")
struct KeyNotationTests {
	@Test("the screen reader's key is `sr` everywhere, and VoiceOver's own spelling is `vo`")
	func theReaderKey() {
		#expect(KeyNotation.readerKey == "sr")
		#expect(KeyNotation.readerKeyAliases["voiceover"] == "vo")
		#expect(KeyNotation.readerKeyAliases["nvda"] == "nvda")
	}

	@Test("every platform the contract names has a table, reachable by its platform")
	func everyPlatformHasATable() {
		#expect(Set(KeyNotation.platforms.keys) == [.windows, .macos])
		#expect(KeyNotation.platforms[.macos]?.modifiers == KeyNotation.macos.modifiers)
	}

	@Test("every spelling is lower-cased, so a lookup of a lower-cased token is the whole rule")
	func spellingsAreLowerCased() {
		for table in KeyNotation.platforms.values {
			for spelling in [table.modifiers, table.keys, table.corrections].flatMap({ Array($0.keys) }) {
				#expect(spelling == spelling.lowercased(), "\(spelling)")
			}
		}
	}

	@Test("`delete` is a different key on each platform, which is why it is in both tables")
	func deleteFollowsEachPlatform() {
		#expect(KeyNotation.macos.keys["delete"] == "delete")
		#expect(KeyNotation.macos.corrections["backspace"] == "delete")
		#expect(KeyNotation.windows.keys["delete"] == "delete")
		#expect(KeyNotation.windows.corrections["forwarddelete"] == "delete")
	}

	@Test("the Mac's synonyms name one key each")
	func macSynonyms() {
		#expect(KeyNotation.macos.modifiers["cmd"] == "command")
		#expect(KeyNotation.macos.modifiers["alt"] == "option")
		#expect(KeyNotation.macos.keys["enter"] == "return")
		#expect(KeyNotation.macos.keys["esc"] == "escape")
	}

	@Test("a Windows-only name is in the Windows table and nowhere in the macOS one")
	func windowsOnlyNames() {
		for name in ["windows", "win"] {
			#expect(KeyNotation.windows.modifiers[name] != nil)
			#expect(KeyNotation.macos.modifiers[name] == nil)
		}
		for name in ["insert", "applications", "f21", "numlock"] {
			#expect(KeyNotation.windows.keys[name] != nil)
			#expect(KeyNotation.macos.keys[name] == nil)
		}
	}
}
