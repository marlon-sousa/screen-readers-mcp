// ROLE: entity, the operating system a reader runs on, as `hello` reports it.
// Not an enum: a consumer keeps a platform it does not know and reports it as sent.

public struct Platform: RawRepresentable, Codable, Hashable, Sendable {
	public let rawValue: String

	public init(rawValue: String) {
		self.rawValue = rawValue
	}

	public static let windows = Platform(rawValue: "windows")
	public static let macos = Platform(rawValue: "macos")
}
