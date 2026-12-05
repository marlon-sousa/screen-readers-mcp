// ROLE: entity, the code a refused command's error carries for a consumer to act on.
// Not an enum: an error with a code a newer peer invented must still read as an error.

public struct ErrorCode: RawRepresentable, Codable, Hashable, Sendable {
	public let rawValue: String

	public init(rawValue: String) {
		self.rawValue = rawValue
	}

	public static let userIsTyping = ErrorCode(rawValue: "userIsTyping")
	public static let listenFirst = ErrorCode(rawValue: "listenFirst")
	/// `ErrorInfo.data` carries `gesture` and `reason`; nothing was pressed.
	public static let invalidGesture = ErrorCode(rawValue: "invalidGesture")
	/// `ErrorInfo.data` carries `by`: `person`, or `timeout` when nobody answered.
	public static let declined = ErrorCode(rawValue: "declined")
}
