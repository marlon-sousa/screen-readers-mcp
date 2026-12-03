// ROLE: entity, `listenToUser`'s result and the messages it carries; the command has no params.
// This bridge does not advertise `converse`, so it never answers the command; the shapes keep the gate whole.

public struct UserMessage: Codable, Equatable, Sendable {
	public var text: String
	public var cancelled: Bool
	public var sentAt: String
	/// nil when the message answered no `askUser` ticket.
	public var replyTo: String?
	/// nil when focus returned where it was before the dialog.
	public var focusNote: String?

	public init(text: String, cancelled: Bool, sentAt: String, replyTo: String? = nil, focusNote: String? = nil) {
		self.text = text
		self.cancelled = cancelled
		self.sentAt = sentAt
		self.replyTo = replyTo
		self.focusNote = focusNote
	}
}

public struct ListenToUserResult: Codable, Equatable, Sendable {
	public var state: ConversationState
	public var messages: [UserMessage]

	public init(state: ConversationState, messages: [UserMessage]) {
		self.state = state
		self.messages = messages
	}
}
