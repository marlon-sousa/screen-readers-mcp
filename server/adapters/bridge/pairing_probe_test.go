// screenreader-mcp adapters -- tests for pairing_probe.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package bridge_test

import (
	"errors"
	"io"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/bridge"
	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

// pinnedFake presents key and serves fake behind the preamble, as the TLS leaf over a real bridge would.
func pinnedFake(key entities.KeyPin, fake *testsupport.FakeBridge) adapterports.PinnedDialer {
	return func(_ string, pin entities.KeyPin) (adapterports.Transport, error) {
		if pin != key {
			return nil, &entities.PinMismatchError{Expected: pin, Presented: key}
		}
		return fake.ConnectThroughPreamble(thePassword), nil
	}
}

func probeFor(t *testing.T, fake *testsupport.FakeBridge) (*bridge.PairingProbe, entities.Endpoint) {
	t.Helper()
	endpoint := testsupport.Endpoint(t, "tls:192.168.1.20:8765")
	endpoint.Pin = testsupport.NewIdentity(t).Pin
	probe := bridge.NewPairingProbe(pinnedFake(endpoint.Pin, fake), fakes.NewFakeClock(), fakes.NewFakeLog())
	return probe, endpoint
}

// inUse is a bridge serving another session: it closes every connection before the handshake.
func inUse(string, entities.KeyPin) (adapterports.Transport, error) {
	return nil, &bridge.ClosedAtOnceError{Cause: io.EOF}
}

func TestCheckKeyAcceptsThePinnedKeyAndSendsNothing(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	probe, endpoint := probeFor(t, fake)

	if err := probe.CheckKey(endpoint); err != nil {
		t.Fatalf("CheckKey: %v", err)
	}
	if len(fake.Received()) != 0 {
		t.Errorf("the bridge received %v from a key check", fake.Received())
	}
}

func TestCheckKeyRefusesAnotherKey(t *testing.T) {
	probe, endpoint := probeFor(t, testsupport.NewFakeBridge(testsupport.BridgeOptions{}))
	endpoint.Pin = testsupport.NewIdentity(t).Pin

	var mismatch *entities.PinMismatchError
	if err := probe.CheckKey(endpoint); !errors.As(err, &mismatch) {
		t.Errorf("err = %v, want a pin mismatch", err)
	}
}

func TestAuthenticateLearnsTheReaderAndEndsTheSession(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{Reader: wire.ReaderInfo{Name: "nvda", Version: "2026.1"}})
	probe, endpoint := probeFor(t, fake)

	answer, err := probe.Authenticate(endpoint, thePassword)

	if err != nil {
		t.Fatalf("Authenticate: %v", err)
	}
	if answer.Reader != "nvda" {
		t.Errorf("answer = %+v, want the reader hello named", answer)
	}
	if !fake.SawBye() {
		t.Error("the probe's session was not ended with bye")
	}
}

func TestAuthenticateReportsAWrongPassword(t *testing.T) {
	probe, endpoint := probeFor(t, testsupport.NewFakeBridge(testsupport.BridgeOptions{}))

	_, err := probe.Authenticate(endpoint, "not it")

	var refused *bridge.RefusedError
	if !errors.As(err, &refused) || refused.Reason != bridge.ReasonWrongPassword {
		t.Errorf("err = %v, want a wrong-password refusal", err)
	}
}

func TestABridgeInUseFailsTheKeyCheckAsInUse(t *testing.T) {
	probe := bridge.NewPairingProbe(inUse, fakes.NewFakeClock(), fakes.NewFakeLog())

	err := probe.CheckKey(pairedEndpoint(t))

	var closed *bridge.ClosedAtOnceError
	if !errors.As(err, &closed) {
		t.Errorf("err = %v, want the bridge reported as closing at once", err)
	}
}

func TestABridgeInUseFailsAuthenticationAsInUse(t *testing.T) {
	probe := bridge.NewPairingProbe(inUse, fakes.NewFakeClock(), fakes.NewFakeLog())

	answer, err := probe.Authenticate(pairedEndpoint(t), thePassword)

	var closed *bridge.ClosedAtOnceError
	if !errors.As(err, &closed) || answer.Reader != "" {
		t.Errorf("answer = %+v, err = %v; want no answer and the bridge reported as closing at once", answer, err)
	}
}
