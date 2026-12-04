// screenreader-mcp fakes -- FakePairingProbe: the PairingProbe port double.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: test double for domain/ports/pairing_probe.go: a bridge with one key and one password.
// USED BY: the pair controller tests.
package fakes

import (
	"errors"
	"sync"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

// ErrFakeWrongPassword is what the fake bridge answers to any password but its own.
var ErrFakeWrongPassword = errors.New("fake: the bridge refused the password")

type FakePairingProbe struct {
	mu        sync.Mutex
	key       entities.KeyPin
	password  string
	answer    ports.PairingAnswer
	failure   error
	keyChecks int
	passwords []string
}

var _ ports.PairingProbe = (*FakePairingProbe)(nil)

// NewFakePairingProbe's bridge presents key, accepts password, and answers as given.
func NewFakePairingProbe(key entities.KeyPin, password string, answer ports.PairingAnswer) *FakePairingProbe {
	return &FakePairingProbe{key: key, password: password, answer: answer}
}

// FailWith makes every later connection fail with err before the key is seen, as a bridge in use does.
func (f *FakePairingProbe) FailWith(err error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.failure = err
}

func (f *FakePairingProbe) KeyChecks() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.keyChecks
}

func (f *FakePairingProbe) PasswordsSent() []string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return append([]string(nil), f.passwords...)
}

func (f *FakePairingProbe) CheckKey(endpoint entities.Endpoint) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.keyChecks++
	return f.verify(endpoint)
}

func (f *FakePairingProbe) Authenticate(endpoint entities.Endpoint, password string) (ports.PairingAnswer, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if err := f.verify(endpoint); err != nil {
		return ports.PairingAnswer{}, err
	}
	f.passwords = append(f.passwords, password)
	if password != f.password {
		return ports.PairingAnswer{}, ErrFakeWrongPassword
	}
	return f.answer, nil
}

func (f *FakePairingProbe) verify(endpoint entities.Endpoint) error {
	if f.failure != nil {
		return f.failure
	}
	if endpoint.Pin != f.key {
		return &entities.PinMismatchError{Expected: endpoint.Pin, Presented: f.key}
	}
	return nil
}
