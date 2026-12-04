// ROLE: leaf adapter implementing the MachineDescriber port over ProcessInfo, the preferred languages and
// Text Input Services.
// BUILT BY: Wiring, once per process.
// USED BY: the Hello and PressGesture handlers, through the port.

import Carbon.HIToolbox
import Foundation
import ScreenReaderWire
import VoiceOverBridgeDomain

public final class SystemMachineDescriber: MachineDescriber {
	public init() {}

	public func describe() -> MachineInfo {
		MachineInfo(
			platform: .macos,
			platformVersion: ProcessInfo.processInfo.operatingSystemVersionString,
			language: (Locale.preferredLanguages.first ?? "").replacingOccurrences(of: "-", with: "_"),
			keyboardLayout: Self.inputSourceName()
		)
	}

	private static func inputSourceName() -> String {
		guard let source = TISCopyCurrentKeyboardInputSource()?.takeRetainedValue(),
			let raw = TISGetInputSourceProperty(source, kTISPropertyLocalizedName)
		else {
			return ""
		}
		return Unmanaged<CFString>.fromOpaque(raw).takeUnretainedValue() as String
	}
}
