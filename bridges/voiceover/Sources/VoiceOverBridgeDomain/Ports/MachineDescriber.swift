// ROLE: port -- the machine the reader runs on, as `hello` reports it.
// IMPLEMENTED BY: SystemMachineDescriber; FakeMachineDescriber.
// BUILT BY: Wiring, once per process, and handed to the session in the AdapterSet.
// USED BY: the Hello handler, once per handshake, and the PressGesture handler to name the layout in a refusal.

import ScreenReaderWire

public protocol MachineDescriber: AnyObject {
	/// Read per call, never cached: the keyboard layout can change between sessions.
	/// A field the system will not answer is the empty string, never a guess.
	func describe() -> MachineInfo
}
