// ROLE: entity, `ping`'s result; the command has no params.
// `suppressing` is nil when the bridge cannot tell whether speech is being suppressed.
// `conversation` is nil from a bridge that does not list `interact.listen`, which this one is.

public struct PingResult: Codable, Equatable, Sendable {
	public var ok: Bool = true
	public var suppressing: Bool?
	public var conversation: ConversationState?

	public init(ok: Bool = true, suppressing: Bool? = nil, conversation: ConversationState? = nil) {
		self.ok = ok
		self.suppressing = suppressing
		self.conversation = conversation
	}

	public init(from decoder: any Decoder) throws {
		let box = try decoder.container(keyedBy: CodingKeys.self)
		ok = try box.decode(Bool.self, forKey: .ok, orDefault: ok)
		suppressing = try box.decodeIfPresent(Bool.self, forKey: .suppressing)
		conversation = try box.decodeIfPresent(ConversationState.self, forKey: .conversation)
	}
}
