// ROLE: entity, the lines a TLS connection exchanges before `hello`: the password, and the bridge's answer.
// `type` is "authenticate", "authenticated" or "refused" respectively; `reason` is "wrong-password",
// "locked-out" or "busy", carried as a string so an unknown reason still reads as a refusal.

public struct AuthenticateRequest: Codable, Equatable, Sendable {
	public var type: String
	public var password: String

	public init(type: String, password: String) {
		self.type = type
		self.password = password
	}
}

public struct Authenticated: Codable, Equatable, Sendable {
	public var type: String

	public init(type: String) {
		self.type = type
	}
}

/// The bridge closes the connection after sending this.
public struct Refused: Codable, Equatable, Sendable {
	public var type: String
	public var reason: String
	public var message: String

	public init(type: String, reason: String, message: String) {
		self.type = type
		self.reason = reason
		self.message = message
	}
}
