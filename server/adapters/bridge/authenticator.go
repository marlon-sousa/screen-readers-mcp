// screenreader-mcp adapters -- Authenticator: the preamble before `hello` on a TLS endpoint.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter that opens a TLS endpoint through the PinnedDialer seam, sends `authenticate`, and turns the answer
// into a ready transport or the error a person can act on.
// BUILT BY: wiring/wiring.go; pairing_probe.go, with the password the person typed.
// USED BY: endpoint.go's dialer factory, once per TLS dial.
package bridge

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"time"

	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

const (
	preambleAuthenticate  = "authenticate"
	preambleAuthenticated = "authenticated"
	preambleRefused       = "refused"

	ReasonWrongPassword = "wrong-password"
	ReasonLockedOut     = "locked-out"

	// authenticateAnswerTimeout outlasts the bridge's own 10-second bound and one password check.
	authenticateAnswerTimeout = 15 * time.Second

	maxPreambleLine = 64 * 1024
)

// RefusedError is a bridge's `refused` line, read in the preamble.
type RefusedError struct {
	Reason  string
	Message string
}

func (e *RefusedError) Error() string {
	switch e.Reason {
	case ReasonWrongPassword:
		return "the bridge refused the password"
	case ReasonLockedOut:
		return "the bridge has blocked this machine after repeated wrong passwords, and a person at it must " +
			"unblock the address in the bridge's Unblock addresses dialog; fix the stored password with " +
			"`screenreader-mcp pair` first"
	default:
		return fmt.Sprintf("the bridge refused the connection (%s): %s", e.Reason, e.Message)
	}
}

type Authenticator struct {
	credentials ports.CredentialStore
	dial        adapterports.PinnedDialer
	clock       ports.Clock
}

func NewAuthenticator(credentials ports.CredentialStore, dial adapterports.PinnedDialer, clock ports.Clock) *Authenticator {
	return &Authenticator{credentials: credentials, dial: dial, clock: clock}
}

// Dialer looks the password up before connecting, so a missing credential costs no connection attempt.
func (a *Authenticator) Dialer(endpoint entities.Endpoint) adapterports.Dialer {
	return func() (adapterports.Transport, error) {
		password, err := a.credentials.Lookup(endpoint.Credential)
		if err != nil {
			return nil, err
		}
		transport, err := a.Open(endpoint, password)
		var refused *RefusedError
		if errors.As(err, &refused) && refused.Reason == ReasonWrongPassword {
			return nil, fmt.Errorf("%w for credential %q: correct %s if it is set, otherwise run "+
				"`screenreader-mcp pair` again", err, endpoint.Credential,
				a.credentials.EnvironmentVariable(endpoint.Credential))
		}
		return transport, err
	}
}

// Open returns a transport on which `hello` is the next thing to send.
func (a *Authenticator) Open(endpoint entities.Endpoint, password string) (adapterports.Transport, error) {
	transport, err := a.dial(endpoint.Address, endpoint.Pin)
	if err != nil {
		return nil, err
	}
	if err := a.authenticate(transport, password); err != nil {
		_ = transport.Close()
		return nil, err
	}
	return transport, nil
}

func (a *Authenticator) authenticate(transport adapterports.Transport, password string) error {
	request, err := json.Marshal(wire.AuthenticateRequest{Type: preambleAuthenticate, Password: password})
	if err != nil {
		return errors.New("encoding authenticate failed")
	}
	if err := writeAllTo(transport, append(request, '\n')); err != nil {
		return fmt.Errorf("sending authenticate: %w", err)
	}

	line, err := a.readOneLine(transport)
	if err != nil {
		return err
	}
	var answer wire.Refused
	if err := json.Unmarshal(line, &answer); err != nil {
		return fmt.Errorf("the bridge answered authenticate with something that is not a JSON object: %w", err)
	}
	switch answer.Type {
	case preambleAuthenticated:
		return nil
	case preambleRefused:
		return &RefusedError{Reason: answer.Reason, Message: answer.Message}
	default:
		return fmt.Errorf("the bridge answered authenticate with type %q", answer.Type)
	}
}

// readOneLine reads a byte at a time, so nothing after the answer is consumed before the JSON-lines client exists.
func (a *Authenticator) readOneLine(transport adapterports.Transport) ([]byte, error) {
	deadline := a.clock.Now().Add(authenticateAnswerTimeout)
	var line []byte
	one := make([]byte, 1)
	for {
		n, err := transport.Read(one)
		if n == 1 {
			if one[0] == '\n' {
				return line, nil
			}
			if len(line) >= maxPreambleLine {
				return nil, errors.New("the bridge's answer to authenticate is too long to be one")
			}
			line = append(line, one[0])
			continue
		}
		switch {
		case err == nil, errors.Is(err, os.ErrDeadlineExceeded):
		case errors.Is(err, io.EOF):
			return nil, errors.New("the bridge closed the connection without answering authenticate")
		default:
			return nil, fmt.Errorf("reading the answer to authenticate: %w", err)
		}
		if !a.clock.Now().Before(deadline) {
			return nil, fmt.Errorf("the bridge did not answer authenticate within %s", authenticateAnswerTimeout)
		}
	}
}

func writeAllTo(transport adapterports.Transport, data []byte) error {
	for len(data) > 0 {
		n, err := transport.Write(data)
		if err != nil {
			return err
		}
		data = data[n:]
	}
	return nil
}
