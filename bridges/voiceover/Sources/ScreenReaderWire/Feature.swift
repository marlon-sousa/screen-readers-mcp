// ROLE: entity, one thing a bridge serves whole, listed once per session in `hello`.
// Not an enum: a consumer keeps a feature name it does not know and uses it for nothing; an enum would reject it.
// A typo in a static member is therefore a feature nobody lists, not a compile error.

public struct Feature: RawRepresentable, Codable, Hashable, Sendable {
	public let rawValue: String

	public init(rawValue: String) {
		self.rawValue = rawValue
	}

	public static let inputKeys = Feature(rawValue: "input.keys")
	public static let inputText = Feature(rawValue: "input.text")
	public static let interactAnnounce = Feature(rawValue: "interact.announce")
	public static let interactAsk = Feature(rawValue: "interact.ask")
	public static let interactListen = Feature(rawValue: "interact.listen")
	public static let querySpeech = Feature(rawValue: "query.speech")
	public static let queryBraille = Feature(rawValue: "query.braille")
	public static let queryFocus = Feature(rawValue: "query.focus")
	public static let queryState = Feature(rawValue: "query.state")
	public static let queryConfig = Feature(rawValue: "query.config")
	public static let queryLog = Feature(rawValue: "query.log")
	public static let queryPage = Feature(rawValue: "query.page")
	public static let queryGuidance = Feature(rawValue: "query.guidance")
	public static let controlScreenReaderState = Feature(rawValue: "controlScreenReader.state")
	public static let controlScreenReaderConfig = Feature(rawValue: "controlScreenReader.config")
	public static let controlScreenReaderLogLevel = Feature(rawValue: "controlScreenReader.logLevel")

	public static let known: Set<Feature> = [
		.inputKeys, .inputText, .interactAnnounce, .interactAsk, .interactListen,
		.querySpeech, .queryBraille, .queryFocus, .queryState, .queryConfig, .queryLog, .queryPage,
		.queryGuidance, .controlScreenReaderState, .controlScreenReaderConfig,
		.controlScreenReaderLogLevel,
	]

	public var isKnown: Bool { Feature.known.contains(self) }
}
