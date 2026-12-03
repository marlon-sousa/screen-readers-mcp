// screenreader-mcp domain -- the PairingProbe port.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, reaching a bridge named by its address and pin to prove its key and a password before anything
// is written.
// IMPLEMENTED BY: adapters/bridge/pairing_probe.go, and fakes/pairing_probe.go.
// USED BY: the pair controller.
package ports

import "github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"

type PairingAnswer struct {
	Reader string
}

type PairingProbe interface {
	// CheckKey connects, compares the presented key with the endpoint's pin, and hangs up without authenticating.
	CheckKey(endpoint entities.Endpoint) error

	// Authenticate checks the key again, proves the password, and on success learns the reader's name.
	Authenticate(endpoint entities.Endpoint, password string) (PairingAnswer, error)
}
