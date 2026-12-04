// screenreader-mcp adapters -- tests for endpoint.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package bridge_test

import (
	"runtime"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/bridge"
	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

// countingDialer stands in for the TLS leaf and records whether anything was dialed.
type countingDialer struct {
	calls int
}

func (d *countingDialer) dial(string, entities.KeyPin) (adapterports.Transport, error) {
	d.calls++
	return fakes.NewFakeTransport(nil), nil
}

func dialers(credentials *fakes.FakeCredentialStore, leaf *countingDialer) bridge.DialerFactory {
	return bridge.Dialers(bridge.NewAuthenticator(credentials, leaf.dial, fakes.NewFakeClock()))
}

func pairedEndpoint(t *testing.T) entities.Endpoint {
	t.Helper()
	endpoint := testsupport.Endpoint(t, "tls:192.168.1.20:8765")
	endpoint.Pin = testsupport.NewIdentity(t).Pin
	endpoint.Credential = "lab"
	return endpoint
}

func TestDialersResolveTheLocalEndpointOnEveryPlatform(t *testing.T) {
	for _, spec := range []string{"local:nvdaMcpBridge", "pipe:nvdaMcpBridge"} {
		dial, err := dialers(fakes.NewFakeCredentialStore(), &countingDialer{})(testsupport.Endpoint(t, spec))
		if err != nil || dial == nil {
			t.Errorf("Dialers(%s) = %v, %v; want a dialer", spec, dial, err)
		}
	}
}

func TestDialersRefuseATLSEndpointWithoutItsPinOrCredential(t *testing.T) {
	complete := pairedEndpoint(t)
	noPin, noCredential := complete, complete
	noPin.Pin = entities.KeyPin{}
	noCredential.Credential = ""

	for name, endpoint := range map[string]entities.Endpoint{"no pin": noPin, "no credential": noCredential} {
		t.Run(name, func(t *testing.T) {
			_, err := dialers(fakes.NewFakeCredentialStore(), &countingDialer{})(endpoint)
			if err == nil || !strings.Contains(err.Error(), "pair") {
				t.Errorf("err = %v, want a refusal pointing at pair", err)
			}
		})
	}
}

func TestATLSDialLooksUpTheCredentialBeforeConnecting(t *testing.T) {
	leaf := &countingDialer{}
	dial, err := dialers(fakes.NewFakeCredentialStore(), leaf)(pairedEndpoint(t))
	if err != nil {
		t.Fatalf("Dialers: %v", err)
	}

	if _, err := dial(); err == nil || !strings.Contains(err.Error(), `"lab"`) {
		t.Errorf("err = %v, want the missing credential named", err)
	}
	if leaf.calls != 0 {
		t.Error("a connection was opened with no password to send")
	}
}

// Windows has no sockaddr_un length limit, so the case is POSIX-only.
func TestDialersRefuseAnOverlongSocketPath(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("sockaddr_un has no counterpart in the named-pipe namespace")
	}
	address := "/tmp/" + strings.Repeat("a", entities.MaxLocalSocketPath) + ".sock"

	_, err := dialers(fakes.NewFakeCredentialStore(), &countingDialer{})(testsupport.Endpoint(t, "local:"+address))

	if err == nil {
		t.Fatal("Dialers succeeded on a path no unix socket can carry")
	}
	if !strings.Contains(err.Error(), "bytes") {
		t.Errorf("error %q does not say what the limit is", err)
	}
}
