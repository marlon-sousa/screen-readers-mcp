// screenreader-mcp adapters -- the PinnedDialer seam.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter seam between adapters, invisible to the domain: a TLS connection whose key matched a pin.
// IMPLEMENTED BY: adapters/bridge/tls_transport.go, and test listeners that hand back an in-memory transport.
// USED BY: adapters/bridge/authenticator.go and adapters/bridge/pairing_probe.go.
package ports

import "github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"

// PinnedDialer has sent nothing when it returns. Its error wraps *entities.PinMismatchError when the key differs, and
// is a *bridge.ClosedAtOnceError when the bridge closed the connection before the handshake finished.
type PinnedDialer func(address string, pin entities.KeyPin) (Transport, error)
