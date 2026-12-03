// screenreader-mcp adapters -- tests for authenticator.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package bridge_test

import (
	"encoding/json"
	"errors"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/bridge"
	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
)

const thePassword = "hunter2-but-longer"

// scriptedBridge is a PinnedDialer handing out one fake transport whose answers the test queues.
func scriptedBridge(transport *fakes.FakeTransport) adapterports.PinnedDialer {
	return func(string, entities.KeyPin) (adapterports.Transport, error) { return transport, nil }
}

func openWith(t *testing.T, answer string) (adapterports.Transport, *fakes.FakeTransport, error) {
	t.Helper()
	clock := fakes.NewFakeClock()
	transport := fakes.NewFakeTransport(clock)
	if answer != "" {
		transport.QueueLine(answer)
	}
	authenticator := bridge.NewAuthenticator(fakes.NewFakeCredentialStore(), scriptedBridge(transport), clock)
	opened, err := authenticator.Open(pairedEndpoint(t), thePassword)
	return opened, transport, err
}

func TestTheFirstLineSentIsAuthenticateWithThePassword(t *testing.T) {
	_, transport, err := openWith(t, `{"type": "authenticated"}`)
	if err != nil {
		t.Fatalf("Open: %v", err)
	}

	sent := string(transport.Written())
	if !strings.HasSuffix(sent, "\n") || strings.Count(sent, "\n") != 1 {
		t.Fatalf("sent %q, want exactly one line", sent)
	}
	var request wire.AuthenticateRequest
	if err := json.Unmarshal([]byte(sent), &request); err != nil {
		t.Fatalf("the line is not JSON: %v", err)
	}
	if request.Type != "authenticate" || request.Password != thePassword {
		t.Errorf("sent %+v", request)
	}
}

func TestNothingAfterTheAnswerIsConsumed(t *testing.T) {
	clock := fakes.NewFakeClock()
	transport := fakes.NewFakeTransport(clock)
	transport.QueueRead([]byte("{\"type\": \"authenticated\"}\n{\"id\": 1}\n"))
	authenticator := bridge.NewAuthenticator(fakes.NewFakeCredentialStore(), scriptedBridge(transport), clock)

	opened, err := authenticator.Open(pairedEndpoint(t), thePassword)
	if err != nil {
		t.Fatalf("Open: %v", err)
	}

	rest := make([]byte, 64)
	n, _ := opened.Read(rest)
	if got := string(rest[:n]); got != "{\"id\": 1}\n" {
		t.Errorf("left on the transport %q; the line after the answer belongs to the session", got)
	}
}

func TestEachRefusalBecomesARefusedErrorAndClosesTheTransport(t *testing.T) {
	for _, c := range []struct {
		reason  string
		message string
		says    string
	}{
		{bridge.ReasonWrongPassword, "Wrong password.", "refused the password"},
		{bridge.ReasonLockedOut, "Try again after 14:05.", "Try again after 14:05."},
		{bridge.ReasonBusy, "Held by 192.168.1.9 since 13:58.", "Held by 192.168.1.9 since 13:58."},
		{"rate-limited", "Slow down.", "rate-limited"},
	} {
		t.Run(c.reason, func(t *testing.T) {
			line, _ := json.Marshal(wire.Refused{Type: "refused", Reason: c.reason, Message: c.message})

			_, transport, err := openWith(t, string(line))

			var refused *bridge.RefusedError
			if !errors.As(err, &refused) || refused.Reason != c.reason {
				t.Fatalf("err = %v, want a refusal for %s", err, c.reason)
			}
			if !strings.Contains(err.Error(), c.says) {
				t.Errorf("error %q does not say %q", err, c.says)
			}
			if !transport.Closed() {
				t.Error("the transport was left open after a refusal")
			}
		})
	}
}

func TestAWrongPasswordNamesTheCredentialItsVariableAndPair(t *testing.T) {
	clock := fakes.NewFakeClock()
	transport := fakes.NewFakeTransport(clock)
	transport.QueueLine(`{"type": "refused", "reason": "wrong-password", "message": "Wrong password."}`)
	credentials := fakes.NewFakeCredentialStore()
	_ = credentials.Store("lab", thePassword)
	authenticator := bridge.NewAuthenticator(credentials, scriptedBridge(transport), clock)

	_, err := authenticator.Dialer(pairedEndpoint(t))()

	for _, named := range []string{`"lab"`, "FAKE_CREDENTIAL_LAB", "pair"} {
		if err == nil || !strings.Contains(err.Error(), named) {
			t.Errorf("error %v does not name %s", err, named)
		}
	}
	if strings.Contains(err.Error(), thePassword) {
		t.Error("the error carries the password")
	}
}

func TestAnAnswerOfAnotherTypeIsAFault(t *testing.T) {
	_, transport, err := openWith(t, `{"type": "hello"}`)

	if err == nil || !strings.Contains(err.Error(), "hello") {
		t.Errorf("err = %v, want the unexpected type named", err)
	}
	if !transport.Closed() {
		t.Error("the transport was left open")
	}
}

func TestABridgeThatHangsUpInsteadOfAnsweringIsReported(t *testing.T) {
	clock := fakes.NewFakeClock()
	transport := fakes.NewFakeTransport(clock)
	transport.QueueEOF()
	authenticator := bridge.NewAuthenticator(fakes.NewFakeCredentialStore(), scriptedBridge(transport), clock)

	_, err := authenticator.Open(pairedEndpoint(t), thePassword)

	if err == nil || !strings.Contains(err.Error(), "without answering authenticate") {
		t.Errorf("err = %v, want a closed connection reported against authenticate", err)
	}
}

func TestASilentBridgeTimesOut(t *testing.T) {
	_, transport, err := openWith(t, "")

	if err == nil || !strings.Contains(err.Error(), "did not answer authenticate") {
		t.Errorf("err = %v, want a timeout", err)
	}
	if !transport.Closed() {
		t.Error("the transport was left open")
	}
}

func TestAPinMismatchSendsNothing(t *testing.T) {
	refusing := func(string, entities.KeyPin) (adapterports.Transport, error) {
		return nil, &entities.PinMismatchError{}
	}
	credentials := fakes.NewFakeCredentialStore()
	_ = credentials.Store("lab", thePassword)
	authenticator := bridge.NewAuthenticator(credentials, refusing, fakes.NewFakeClock())

	_, err := authenticator.Dialer(pairedEndpoint(t))()

	var mismatch *entities.PinMismatchError
	if !errors.As(err, &mismatch) {
		t.Errorf("err = %v, want the pin mismatch itself", err)
	}
}
