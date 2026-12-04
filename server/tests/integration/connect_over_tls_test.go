//go:build integration

// screenreader-mcp tests -- connecting to a bridge over real loopback TLS.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: integration scenario over the real TLS leaf, pin check and authenticate preamble, through the production
// dialing composition, against a Go test bridge with a throwaway identity.
package integration_test

import (
	"crypto/tls"
	"encoding/json"
	"errors"
	"net"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/bridge"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

// newHandshake holds no credential, which is all a local endpoint needs.
func newHandshake() *bridge.Handshake {
	return newHandshakeWith(fakes.NewFakeCredentialStore())
}

func newHandshakeWith(credentials *fakes.FakeCredentialStore) *bridge.Handshake {
	clock := fakes.NewFakeClock()
	authenticator := bridge.NewAuthenticator(credentials, bridge.DialPinned, clock)
	return bridge.NewHandshake(bridge.Dialers(authenticator), clock, fakes.NewFakeLog())
}

func holding(name, password string) *fakes.FakeCredentialStore {
	credentials := fakes.NewFakeCredentialStore()
	_ = credentials.Store(name, password)
	return credentials
}

func tlsReader(endpoints ...entities.Endpoint) entities.ConfiguredReader {
	return entities.ConfiguredReader{Name: "nvda", Endpoints: endpoints}
}

func dialTLS(t *testing.T, listener *testsupport.TLSBridge, credentials *fakes.FakeCredentialStore) (*ports.ReaderConnection, error) {
	t.Helper()
	connection, err := newHandshakeWith(credentials).Dial(
		tlsReader(listener.Endpoint), ports.SessionOptions{Mode: entities.CaptureSilent})
	if err == nil {
		t.Cleanup(func() { connection.Lifecycle.Close() })
	}
	return connection, err
}

func TestASessionIsEstablishedOverRealTLS(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Reader: wire.ReaderInfo{Name: "nvda", Version: "2026.1"},
	})
	listener := testsupport.ListenTLS(t, fake, testsupport.TLSOptions{})

	connection, err := dialTLS(t, listener, holding("nvda", listener.Password))
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	if connection.Session.Reader.Name != "nvda" {
		t.Errorf("reader = %q, want the one hello announced", connection.Session.Reader.Name)
	}
	if connection.Endpoint.String() != listener.Endpoint.String() {
		t.Errorf("answered by %s, want %s", connection.Endpoint, listener.Endpoint)
	}
	if attempts := listener.Attempts(); len(attempts) != 1 || attempts[0] != listener.Password {
		t.Errorf("authenticate attempts = %d, want exactly one with the stored password", len(attempts))
	}
}

func TestACommandRoundTripsOverRealTLS(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	fake.Handle(wire.CommandGetSpeech, func(params json.RawMessage) (any, error) {
		return wire.SpeechResult{
			Entries:   []wire.SpeechEntry{{Text: "Edit  blank", Index: 1, LogPosition: 12}},
			FromIndex: 0,
			ToIndex:   1,
		}, nil
	})
	listener := testsupport.ListenTLS(t, fake, testsupport.TLSOptions{})

	connection, err := dialTLS(t, listener, holding("nvda", listener.Password))
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	speech, err := connection.Speech.SpeechSince(0)
	if err != nil {
		t.Fatalf("SpeechSince: %v", err)
	}
	if len(speech.Entries) != 1 || speech.Entries[0].Text != "Edit  blank" || speech.Entries[0].LogPosition != 12 {
		t.Errorf("speech = %+v, want the bridge's own answer", speech)
	}
}

func TestADeadFirstEndpointFallsThroughToTheSecond(t *testing.T) {
	listener := testsupport.ListenTLS(t, testsupport.NewFakeBridge(testsupport.BridgeOptions{}), testsupport.TLSOptions{})

	dead, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("listening: %v", err)
	}
	deadEndpoint := listener.Endpoint
	deadEndpoint.Address = dead.Addr().String()
	dead.Close()

	connection, err := newHandshakeWith(holding("nvda", listener.Password)).Dial(
		tlsReader(deadEndpoint, listener.Endpoint), ports.SessionOptions{Mode: entities.CaptureSilent})
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}
	t.Cleanup(func() { connection.Lifecycle.Close() })

	if connection.Endpoint.String() != listener.Endpoint.String() {
		t.Errorf("answered by %s, want the second endpoint %s", connection.Endpoint, listener.Endpoint)
	}
}

func TestDisconnectingSendsBye(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	listener := testsupport.ListenTLS(t, fake, testsupport.TLSOptions{})

	connection, err := dialTLS(t, listener, holding("nvda", listener.Password))
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}
	if err := connection.Lifecycle.Bye(); err != nil {
		t.Fatalf("Bye: %v", err)
	}
	if !fake.SawBye() {
		t.Error("the bridge never saw bye")
	}
}

func TestAnotherKeyIsRefusedBeforeThePasswordIsSent(t *testing.T) {
	listener := testsupport.ListenTLS(t, testsupport.NewFakeBridge(testsupport.BridgeOptions{}), testsupport.TLSOptions{})
	impostor := listener.Endpoint
	impostor.Pin = testsupport.NewIdentity(t).Pin

	_, err := newHandshakeWith(holding("nvda", listener.Password)).Dial(
		tlsReader(impostor), ports.SessionOptions{Mode: entities.CaptureSilent})

	var mismatch *entities.PinMismatchError
	if !errors.As(err, &mismatch) {
		t.Fatalf("err = %v, want a pin mismatch", err)
	}
	if !strings.Contains(err.Error(), listener.Endpoint.Pin.String()) || !strings.Contains(err.Error(), "pair") {
		t.Errorf("error %q does not name the presented key and the remedy", err)
	}
	if len(listener.Attempts()) != 0 {
		t.Error("the password reached a bridge whose key did not match")
	}
}

func TestAWrongPasswordIsRefusedNamingTheRemedy(t *testing.T) {
	listener := testsupport.ListenTLS(t, testsupport.NewFakeBridge(testsupport.BridgeOptions{}), testsupport.TLSOptions{})

	_, err := dialTLS(t, listener, holding("nvda", "not the password"))

	var refused *bridge.RefusedError
	if !errors.As(err, &refused) || refused.Reason != bridge.ReasonWrongPassword {
		t.Fatalf("err = %v, want a wrong-password refusal", err)
	}
	if !strings.Contains(err.Error(), "pair") || strings.Contains(err.Error(), "not the password") {
		t.Errorf("error %q must point at pair and never carry the password", err)
	}
}

func TestABridgeInUseIsReportedAndNoFurtherEndpointIsTried(t *testing.T) {
	inUse := testsupport.ListenTLS(t, testsupport.NewFakeBridge(testsupport.BridgeOptions{}),
		testsupport.TLSOptions{InUse: true})
	free := testsupport.ListenTLS(t, testsupport.NewFakeBridge(testsupport.BridgeOptions{}), testsupport.TLSOptions{})
	second := free.Endpoint
	second.Pin = inUse.Endpoint.Pin

	_, err := newHandshakeWith(holding("nvda", inUse.Password)).Dial(
		tlsReader(inUse.Endpoint, second), ports.SessionOptions{Mode: entities.CaptureSilent})

	var closed *bridge.ClosedAtOnceError
	if !errors.As(err, &closed) {
		t.Fatalf("err = %v, want the bridge reported as closing at once", err)
	}
	for _, named := range []string{`"nvda"`, inUse.Endpoint.String(), "in use by another session"} {
		if !strings.Contains(err.Error(), named) {
			t.Errorf("error %q does not name %s", err, named)
		}
	}
	if inUse.Connections() == 0 || len(inUse.Attempts()) != 0 {
		t.Errorf("connections %d, passwords %d; want the door reached and no password sent",
			inUse.Connections(), len(inUse.Attempts()))
	}
	if free.Connections() != 0 {
		t.Error("the next endpoint was dialed after a bridge closed the door")
	}
}

func TestPairingABridgeInUseFailsAsInUse(t *testing.T) {
	listener := testsupport.ListenTLS(t, testsupport.NewFakeBridge(testsupport.BridgeOptions{}),
		testsupport.TLSOptions{InUse: true})
	probe := bridge.NewPairingProbe(bridge.DialPinned, fakes.NewFakeClock(), fakes.NewFakeLog())

	var closed *bridge.ClosedAtOnceError
	if err := probe.CheckKey(listener.Endpoint); !errors.As(err, &closed) {
		t.Errorf("CheckKey: err = %v, want the bridge reported as closing at once", err)
	}
	if _, err := probe.Authenticate(listener.Endpoint, listener.Password); !errors.As(err, &closed) {
		t.Errorf("Authenticate: err = %v, want the bridge reported as closing at once", err)
	}
}

func TestAMissingCredentialCostsNoConnection(t *testing.T) {
	listener := testsupport.ListenTLS(t, testsupport.NewFakeBridge(testsupport.BridgeOptions{}), testsupport.TLSOptions{})

	_, err := dialTLS(t, listener, fakes.NewFakeCredentialStore())

	if err == nil || !strings.Contains(err.Error(), `"nvda"`) {
		t.Errorf("err = %v, want the missing credential named", err)
	}
	if listener.Connections() != 0 {
		t.Error("a connection was opened with no password to send")
	}
}

func TestABridgeOfferingOnlyTLS12IsRefused(t *testing.T) {
	identity := testsupport.NewIdentity(t)
	old, err := tls.Listen("tcp", "127.0.0.1:0", &tls.Config{
		MaxVersion:   tls.VersionTLS12,
		Certificates: []tls.Certificate{identity.Certificate},
	})
	if err != nil {
		t.Fatalf("listening: %v", err)
	}
	t.Cleanup(func() { old.Close() })
	go func() {
		for {
			conn, err := old.Accept()
			if err != nil {
				return
			}
			go func() { _ = conn.(*tls.Conn).Handshake(); conn.Close() }()
		}
	}()

	if _, err := bridge.DialPinned(old.Addr().String(), identity.Pin); err == nil {
		t.Error("a TLS 1.2 handshake was accepted")
	}
}

func TestPairingProbesARealTLSBridge(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{Reader: wire.ReaderInfo{Name: "nvda", Version: "2026.1"}})
	listener := testsupport.ListenTLS(t, fake, testsupport.TLSOptions{})
	probe := bridge.NewPairingProbe(bridge.DialPinned, fakes.NewFakeClock(), fakes.NewFakeLog())
	endpoint := listener.Endpoint
	endpoint.Credential = ""

	if err := probe.CheckKey(endpoint); err != nil {
		t.Fatalf("CheckKey: %v", err)
	}
	answer, err := probe.Authenticate(endpoint, listener.Password)
	if err != nil {
		t.Fatalf("Authenticate: %v", err)
	}
	if answer.Reader != "nvda" || !fake.SawBye() {
		t.Errorf("answer = %+v, bye seen %v; want the reader's name and the session ended", answer, fake.SawBye())
	}
}
