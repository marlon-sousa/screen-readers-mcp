// ROLE: entity, whether the person at the reader holds the floor, as `ping` and `listenToUser` report it.

public enum ConversationState: String, Codable, CaseIterable, Sendable {
	case idle
	case typing
	case sent
}
