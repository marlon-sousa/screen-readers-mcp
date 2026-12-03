// screenreader-mcp adapters -- PairingProbe: proving a bridge before it is written down.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter implementing the PairingProbe port by the same TLS, preamble and `hello` an agent's session uses.
// BUILT BY: cmd/screenreader-mcp/pair.go.
// USED BY: the pair controller.
package bridge

import (
	"errors"

	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

type PairingProbe struct {
	dial  adapterports.PinnedDialer
	clock ports.Clock
	log   ports.Log
}

var _ ports.PairingProbe = (*PairingProbe)(nil)

func NewPairingProbe(dial adapterports.PinnedDialer, clock ports.Clock, log ports.Log) *PairingProbe {
	return &PairingProbe{dial: dial, clock: clock, log: log}
}

func (p *PairingProbe) CheckKey(endpoint entities.Endpoint) error {
	transport, err := p.dial(endpoint.Address, endpoint.Pin)
	if err != nil {
		return err
	}
	return transport.Close()
}

// Authenticate opens a live session without normalising anything, only to learn the reader's name, and ends it.
func (p *PairingProbe) Authenticate(endpoint entities.Endpoint, password string) (ports.PairingAnswer, error) {
	authenticator := NewAuthenticator(typedPassword(password), p.dial, p.clock)
	handshake := NewHandshake(func(entities.Endpoint) (adapterports.Dialer, error) {
		return authenticator.Dialer(endpoint), nil
	}, p.clock, p.log)

	normalize := false
	connection, err := handshake.Dial(
		entities.ConfiguredReader{Name: "pairing", Endpoints: []entities.Endpoint{endpoint}},
		ports.SessionOptions{Mode: entities.CaptureLive, Normalize: &normalize},
	)
	var refused *RefusedError
	if errors.As(err, &refused) && refused.Reason == ReasonBusy {
		return ports.PairingAnswer{Busy: true, BusyMessage: refused.Message}, nil
	}
	if err != nil {
		return ports.PairingAnswer{}, err
	}
	_ = connection.Lifecycle.Bye()
	_ = connection.Lifecycle.Close()
	return ports.PairingAnswer{Reader: connection.Session.Reader.Name}, nil
}

// typedPassword is the one credential a pairing has: the one the person just gave.
type typedPassword string

func (t typedPassword) Lookup(string) (string, error) { return string(t), nil }
func (t typedPassword) Store(string, string) error {
	return errors.New("a pairing probe stores nothing")
}
func (t typedPassword) Delete(string) error               { return nil }
func (t typedPassword) EnvironmentVariable(string) string { return "" }
