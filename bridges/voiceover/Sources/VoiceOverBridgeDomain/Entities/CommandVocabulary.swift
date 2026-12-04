// ROLE: entity, what counts as a gesture id on this reader and what is refused before the machine is touched.
// USED BY: the PressGesture handler, which classifies the whole batch before pressing any of it, and
// ReaderEdgeSetup's capture probe.

import Foundation

/// A gesture id this reader cannot accept, and why; carries the id so an agent sending a batch learns which.
public struct GestureIdRefused: Error, Equatable, CustomStringConvertible {
	public let gesture: String
	public let refusal: GestureRefusal
	public let reason: String

	public init(gesture: String, refusal: GestureRefusal, reason: String) {
		self.gesture = gesture
		self.refusal = refusal
		self.reason = reason
	}

	public var description: String {
		"'\(gesture)': \(reason)"
	}
}

public enum CommandVocabulary {
	/// How a person reaches an act that has no key of its own.
	public static let commandsMenuRoute =
		"an act with no key of its own is reached the way a person reaches it: open the Commands menu with "
		+ "\"sr+h\" pressed twice, type the act's name with type_text, and press \"return\""

	/// Classify a gesture id, or refuse it by name with its reason.
	public static func classify(
		_ gesture: String, readerModifier: ModifierSetting
	) throws -> Keystroke {
		if gesture.contains(" "), !gesture.trimmingCharacters(in: .whitespaces).isEmpty {
			throw GestureIdRefused(
				gesture: gesture, refusal: .malformed, reason: reasonNotAKeystroke)
		}
		do {
			return try Keystroke.parse(gesture, readerModifier: readerModifier)
		} catch let malformed as KeystrokeMalformed {
			throw GestureIdRefused(
				gesture: gesture, refusal: malformed.refusal, reason: malformed.reason)
		}
	}

	/// The keystroke's canonical spelling, reported in the transcript and the `pressed` entry; sent back in,
	/// it is accepted and means the same keys.
	public static func identifier(for keystroke: Keystroke) -> String {
		keystroke.described
	}

	/// The refusal for a phrase, which is most often one of the reader's own command names.
	private static let reasonNotAKeystroke =
		"a gesture id has no spaces; join keys pressed together with +. If this is the name of one of the "
		+ "reader's own commands, press the key it is bound to instead (\"sr+m\" for the menu bar, "
		+ "\"sr+f7\" for the time and date); \(commandsMenuRoute)"
}
