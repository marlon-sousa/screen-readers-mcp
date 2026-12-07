// ROLE: entity, whether the agent may move the machine, chosen at `hello` time.

public enum ControlMode: String, Codable, CaseIterable, Sendable {
	case full
	case observe
}
