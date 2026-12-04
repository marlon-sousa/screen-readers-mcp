// ROLE: entity, why a gesture id was refused before anything was pressed.
// USED BY: Keystroke and CommandVocabulary, which name it, and the PressGesture handler, which sends it as the
// error's `data["reason"]` beside the code `invalidGesture`.
// The raw values are the wire contract's own spellings, shared with every other bridge.

public enum GestureRefusal: String, Equatable, Sendable, CaseIterable {
	case malformed
	case sourcePrefix
	case modifierAfterKey
	case repeated
	case notOnPlatform
	case otherReader
	case unknownName
	/// The active keyboard layout has no key for a character the id names.
	case unreachableCharacter
	/// The machine's screen reader key is bound to Caps Lock alone, or could not be read.
	case readerKeyUnresolved
}
