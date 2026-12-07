// screenreader-mcp domain -- ControlMode: whether the agent may move the machine.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: entity; the domain's spelling of the wire's control mode, fixed at hello for the whole session.
// BUILT BY: the agent, through the connect_reader parameter, carried into the handshake in ports.SessionOptions.
// READ BY: adapters/bridge/handshake.go, connect_reader and screenreader://info.
package entities

import "fmt"

type ControlMode string

const (
	// ControlFull is the default: gestures, typed text and configuration are available.
	ControlFull ControlMode = "full"

	// ControlObserve withholds every tool that moves the machine; the bridge refuses them too.
	ControlObserve ControlMode = "observe"
)

func (m ControlMode) String() string { return string(m) }

// ParseControlMode reads the connect_reader parameter; empty means full, anything else unknown is an error.
func ParseControlMode(value string) (ControlMode, error) {
	switch ControlMode(value) {
	case "", ControlFull:
		return ControlFull, nil
	case ControlObserve:
		return ControlObserve, nil
	default:
		return "", fmt.Errorf("control %q: want %q or %q", value, ControlFull, ControlObserve)
	}
}
