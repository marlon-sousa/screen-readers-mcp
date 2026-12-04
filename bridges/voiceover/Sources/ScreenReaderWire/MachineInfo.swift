// ROLE: entity, the machine a reader runs on, carried by `hello`'s result.
// An empty string means the bridge cannot tell, never a guess.

public struct MachineInfo: Codable, Equatable, Sendable {
	public var platform: Platform
	public var platformVersion: String
	/// A locale code, such as `pt_BR`.
	public var language: String
	public var keyboardLayout: String

	public init(platform: Platform, platformVersion: String, language: String, keyboardLayout: String) {
		self.platform = platform
		self.platformVersion = platformVersion
		self.language = language
		self.keyboardLayout = keyboardLayout
	}
}
