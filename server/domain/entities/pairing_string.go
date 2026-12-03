// screenreader-mcp domain -- the pairing string a person carries from a bridge to a server.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: entity, parsing `screenreader-pair:tls:<host>:<port>#sha256=<pin>` into a TLS endpoint carrying its pin.
// USED BY: the pair controller.
package entities

import (
	"fmt"
	"strings"
)

const pairingScheme = "screenreader-pair:"

// ParsePairingString returns a TLS endpoint whose Pin is set and whose Credential is not, since the string carries
// nothing secret.
func ParsePairingString(text string) (Endpoint, error) {
	text = strings.TrimSpace(text)
	rest, found := strings.CutPrefix(text, pairingScheme)
	if !found {
		return Endpoint{}, fmt.Errorf("pairing string %q: want it to start with %s", text, pairingScheme)
	}
	cut := strings.LastIndex(rest, "#")
	if cut < 0 {
		return Endpoint{}, fmt.Errorf("pairing string %q: no '#' and pin after the endpoint", text)
	}
	endpoint, err := ParseEndpoint(rest[:cut])
	if err != nil {
		return Endpoint{}, fmt.Errorf("pairing string: %w", err)
	}
	if endpoint.Kind != TransportTLS {
		return Endpoint{}, fmt.Errorf("pairing string %q: only a tls: endpoint is paired", text)
	}
	pin, err := ParseKeyPin(rest[cut+1:])
	if err != nil {
		return Endpoint{}, fmt.Errorf("pairing string: %w", err)
	}
	endpoint.Pin = pin
	return endpoint, nil
}
