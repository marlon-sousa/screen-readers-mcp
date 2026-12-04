// screenreader-mcp adapters -- endpoint dialing decisions.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter that turns a domain Endpoint into a Dialer over the right leaf: the local endpoint, or TLS through
// the authenticator.
// BUILT BY: wiring.go, which hands Dialers to the handshake as its dialer factory.
// USED BY: handshake.go, once per endpoint it tries.
package bridge

import (
	"fmt"
	"time"

	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

// DefaultConnectTimeout bounds a single local dial attempt; short because a listening local bridge answers at once.
const DefaultConnectTimeout = 2 * time.Second

// Dialers returns how to reach each endpoint, or explains why it will not be dialed.
func Dialers(authenticator *Authenticator) DialerFactory {
	return func(endpoint entities.Endpoint) (adapterports.Dialer, error) {
		switch endpoint.Kind {
		case entities.TransportLocal:
			return localDialer(endpoint.Address)

		case entities.TransportTLS:
			if endpoint.Pin.IsZero() || endpoint.Credential == "" {
				return nil, fmt.Errorf("endpoint %s: a tls endpoint needs a pin and a credential, "+
					"which `screenreader-mcp pair` writes", endpoint)
			}
			return authenticator.Dialer(endpoint), nil

		default:
			return nil, fmt.Errorf("endpoint %s: unknown transport %q", endpoint, endpoint.Kind)
		}
	}
}
