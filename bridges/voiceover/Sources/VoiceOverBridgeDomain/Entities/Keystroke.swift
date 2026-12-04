// ROLE: entity, what a keystroke id means, parsed against the macOS table of `KeyNotation` before anything is
// posted at the machine.
// USED BY: CommandVocabulary, and through it the PressGesture handler; keycodes and the keyboard layout belong
// to the KeyPresser adapter, never here.
// It accepts and refuses exactly what the contract's `parse_gesture` does for macOS, plus the two refusals
// only a bridge can make: `sr` on a machine whose reader key cannot be pressed, and, in the handler, a
// character the layout cannot produce.

import Foundation
import ScreenReaderWire

/// A keystroke id that is not one, and why; carries the id so an agent sending a batch learns which one.
public struct KeystrokeMalformed: Error, Equatable, CustomStringConvertible {
	public let id: String
	public let refusal: GestureRefusal
	public let reason: String

	public init(id: String, refusal: GestureRefusal, reason: String) {
		self.id = id
		self.refusal = refusal
		self.reason = reason
	}

	public var description: String {
		"'\(id)': \(reason)"
	}
}

/// Zero or more keys pressed together while zero or more modifiers are held.
/// A discrete press and release: nothing is held across gestures, and there is no key repeat.
public struct Keystroke: Equatable, Sendable {
	/// The modifiers macOS names, in the order `described` writes them; each raw value is the table's name.
	public enum Modifier: String, CaseIterable, Sendable {
		case fn
		case control
		case option
		case shift
		case command
	}

	/// A key whose position is the same on every layout; each raw value is the macOS table's name for it.
	public enum NamedKey: String, CaseIterable, Sendable {
		case space
		case returnKey = "return"
		case tab
		case escape
		/// The key Apple calls Delete, which erases backward.
		case delete
		case forwardDelete
		case leftArrow
		case rightArrow
		case upArrow
		case downArrow
		case home
		case end
		case pageUp
		case pageDown
		case capsLock
		case f1, f2, f3, f4, f5, f6, f7, f8, f9, f10
		case f11, f12, f13, f14, f15, f16, f17, f18, f19, f20
		case numpad0, numpad1, numpad2, numpad3, numpad4, numpad5, numpad6, numpad7, numpad8, numpad9
		case numpadPlus
		case numpadMinus
		case numpadMultiply
		case numpadDivide
		case numpadDecimal
		case numpadEnter
	}

	/// What is actually pressed, once the modifiers are accounted for.
	public enum Key: Equatable, Sendable {
		/// A character the active layout has to be asked about, lower-cased by the parser.
		case character(Character)
		case named(NamedKey)

		public var described: String {
			switch self {
			case .character(let character): return character == "+" ? "plus" : String(character)
			case .named(let key): return key.rawValue
			}
		}
	}

	public let modifiers: Set<Modifier>

	/// The keys held together, in the order written: the adapter presses them down in this order and releases
	/// them in reverse. Empty means the modifiers are pressed alone.
	public let keys: [Key]

	/// Whether the chord holds every modifier this machine's reader uses for its own commands, so `sr+m` and
	/// `control+option+m` are the same fact; false when the reader's key is Caps Lock or unknown.
	public let holdsReaderModifier: Bool

	public init(modifiers: Set<Modifier>, keys: [Key], holdsReaderModifier: Bool = false) {
		self.modifiers = modifiers
		self.keys = keys
		self.holdsReaderModifier = holdsReaderModifier
	}

	/// This reader's name as `hello` reports it, which picks its own spelling of the reader key.
	public static let readerName = "voiceover"

	/// This reader's own spelling of `KeyNotation.readerKey`: `vo`.
	public static let readerKeyAlias = KeyNotation.readerKeyAliases[readerName] ?? ""

	static let table = KeyNotation.macos

	/// Parse `command+l`, `sr+f7` or `h`, or say by name why it is not a keystroke.
	/// `sr` is resolved against `readerModifier` here or the parse fails, so the adapter never sees it.
	public static func parse(_ id: String, readerModifier: ModifierSetting) throws -> Keystroke {
		func refuse(_ refusal: GestureRefusal, _ why: String) -> KeystrokeMalformed {
			KeystrokeMalformed(id: id, refusal: refusal, reason: why)
		}

		guard !id.isEmpty, !id.contains(where: \.isWhitespace) else {
			throw refuse(.malformed, "a gesture id has no spaces; join keys pressed together with +")
		}
		let tokens = id.split(separator: "+", omittingEmptySubsequences: false).map(String.init)
		guard !tokens.contains(where: \.isEmpty) else {
			throw refuse(.malformed, "a + with no key beside it; the + key itself is written 'plus'")
		}

		var written: [String] = []
		var keys: [Key] = []
		for token in tokens {
			let lowered = token.lowercased()
			if token.count > 1, token.contains(":"), let colon = id.firstIndex(of: ":") {
				let rest = String(id[id.index(after: colon)...])
				throw refuse(.sourcePrefix, "there is no source prefix; write '\(rest)'")
			}
			if let modifier = modifierName(lowered) {
				guard keys.isEmpty else {
					throw refuse(
						.modifierAfterKey, "modifiers come before keys, and '\(token)' follows one")
				}
				guard !written.contains(modifier) else {
					throw refuse(.repeated, "'\(token)' is written twice")
				}
				written.append(modifier)
				continue
			}
			guard let key = keyNamed(token, lowered) else {
				throw unknown(token, lowered, refuse)
			}
			guard !keys.contains(key) else {
				throw refuse(.repeated, "'\(token)' is written twice")
			}
			keys.append(key)
		}

		var modifiers: Set<Modifier> = []
		for name in written {
			if name == KeyNotation.readerKey {
				guard let readers = readerModifierKeys(readerModifier) else {
					throw refuse(.readerKeyUnresolved, reasonReaderKeyUnresolved(readerModifier))
				}
				modifiers.formUnion(readers)
			} else if let modifier = Modifier(rawValue: name) {
				modifiers.insert(modifier)
			}
		}
		return Keystroke(
			modifiers: modifiers,
			keys: keys,
			holdsReaderModifier: holdsReaderModifier(modifiers, readerModifier))
	}

	/// The modifiers this machine's reader holds its own commands with, or nil when the machine does not say.
	/// The single place this mapping lives, so `sr` and `holdsReaderModifier` cannot drift apart.
	public static func readerModifierKeys(_ setting: ModifierSetting) -> Set<Modifier>? {
		switch setting {
		case .controlOption, .controlOptionOrCapsLock: return [.control, .option]
		case .capsLock, .unknown: return nil
		}
	}

	/// The canonical spelling: modifiers in the enumeration's order, then the keys in the order given;
	/// parsing it gives the same keystroke back.
	public var described: String {
		let held = Modifier.allCases.filter(modifiers.contains).map(\.rawValue)
		return (held + keys.map(\.described)).joined(separator: "+")
	}

	private static func holdsReaderModifier(
		_ modifiers: Set<Modifier>, _ setting: ModifierSetting
	) -> Bool {
		guard let readers = readerModifierKeys(setting), !readers.isEmpty else { return false }
		return readers.isSubset(of: modifiers)
	}

	/// The table's name for a modifier token, `sr` for the reader key in either spelling, or nil.
	private static func modifierName(_ lowered: String) -> String? {
		if lowered == KeyNotation.readerKey || lowered == readerKeyAlias {
			return KeyNotation.readerKey
		}
		return table.modifiers[lowered]
	}

	private static func keyNamed(_ token: String, _ lowered: String) -> Key? {
		if lowered == "plus" { return .character("+") }
		if token.count == 1, let original = token.first {
			return .character(lowered.count == 1 ? (lowered.first ?? original) : original)
		}
		guard let name = table.keys[lowered], let named = NamedKey(rawValue: name) else { return nil }
		return .named(named)
	}

	private static func unknown(
		_ token: String, _ lowered: String,
		_ refuse: (GestureRefusal, String) -> KeystrokeMalformed
	) -> KeystrokeMalformed {
		if KeyNotation.readerKeyAliases.values.contains(lowered) {
			return refuse(
				.otherReader,
				"'\(token)' is another screen reader's key; write '\(KeyNotation.readerKey)' or "
					+ "'\(readerKeyAlias)'")
		}
		if let name = table.corrections[lowered] {
			return refuse(
				.notOnPlatform, "'\(token)' is not a macOS key name; macOS calls that key '\(name)'")
		}
		for (platform, other) in KeyNotation.platforms where platform != .macos {
			if other.modifiers[lowered] != nil {
				let own = Set(table.modifiers.values).sorted().joined(separator: ", ")
				return refuse(
					.notOnPlatform,
					"'\(token)' is not a macOS key; macOS's modifiers are \(own), and "
						+ "\(KeyNotation.readerKey) for the screen reader's")
			}
			if other.keys[lowered] != nil {
				return refuse(.notOnPlatform, "'\(token)' does not exist on macOS")
			}
		}
		if token.contains("-") {
			let rewrite = lowered.replacingOccurrences(of: "-", with: "+")
			return refuse(
				.unknownName,
				"'\(token)' is not a key name on macOS; keys pressed together are joined with +, "
					+ "as in '\(rewrite)'")
		}
		let near = nearestNames(to: lowered)
		let hint = near.isEmpty ? "" : "; did you mean \(near.joined(separator: ", "))?"
		return refuse(.unknownName, "'\(token)' is not a key name on macOS\(hint)")
	}

	/// Up to three listed names at least 0.6 alike by the Ratcliff-Obershelp measure, most alike first.
	static func nearestNames(to lowered: String) -> [String] {
		let known = Set(table.modifiers.values).union(table.keys.values).union([KeyNotation.readerKey])
		let scored = known.map { (name: $0, score: similarity(lowered, $0.lowercased())) }
		let close = scored.filter { $0.score >= 0.6 }
		let ranked = close.sorted { $0.score != $1.score ? $0.score > $1.score : $0.name < $1.name }
		return ranked.prefix(3).map { $0.name }
	}

	private static func similarity(_ first: String, _ second: String) -> Double {
		let left = Array(first)
		let right = Array(second)
		guard !left.isEmpty || !right.isEmpty else { return 1 }
		return 2 * Double(matching(left[...], right[...])) / Double(left.count + right.count)
	}

	private static func matching(_ left: ArraySlice<Character>, _ right: ArraySlice<Character>) -> Int {
		var best = (left: left.startIndex, right: right.startIndex, size: 0)
		for i in left.indices {
			for j in right.indices {
				var size = 0
				while i + size < left.endIndex, j + size < right.endIndex,
					left[i + size] == right[j + size]
				{
					size += 1
				}
				if size > best.size { best = (left: i, right: j, size: size) }
			}
		}
		guard best.size > 0 else { return 0 }
		return best.size
			+ matching(left[left.startIndex..<best.left], right[right.startIndex..<best.right])
			+ matching(left[(best.left + best.size)...], right[(best.right + best.size)...])
	}

	private static func reasonReaderKeyUnresolved(_ setting: ModifierSetting) -> String {
		switch setting {
		case .capsLock:
			return "the screen reader's key ('\(KeyNotation.readerKey)', or '\(readerKeyAlias)') is "
				+ "bound to Caps Lock alone on this machine, read from VoiceOver's own preferences. A "
				+ "posted keyboard event cannot hold Caps Lock, so this bridge cannot press it, and "
				+ "'control+option' is not a substitute: those keys are not the modifier here. Nothing "
				+ "was pressed. Ask the person at this machine to let the VoiceOver modifier include "
				+ "Control-Option, in VoiceOver Utility > Commands"
		case .controlOption, .controlOptionOrCapsLock, .unknown:
			return "the screen reader's key ('\(KeyNotation.readerKey)', or '\(readerKeyAlias)') "
				+ "could not be read on this machine: VoiceOver's preferences could not be read, or "
				+ "hold a value this bridge does not know. It will not guess, because Control-Option "
				+ "and Caps Lock are both possible and the wrong one presses something else. Nothing "
				+ "was pressed"
		}
	}
}
