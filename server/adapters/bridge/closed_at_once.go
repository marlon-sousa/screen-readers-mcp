// screenreader-mcp adapters -- recognising a bridge that closed the door at once.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter helper that classifies a connection the bridge ended before the TLS handshake finished, or before it
// answered `hello`, as the error a person can act on.
// USED BY: tls_transport.go, for the connect and the handshake; handshake.go, for `hello`.
package bridge

import (
	"errors"
	"io"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

// ClosedAtOnceError's Cause is what the transport reported, kept for the log and never shown to the person.
type ClosedAtOnceError struct {
	Cause error
}

func (e *ClosedAtOnceError) Error() string {
	return "the bridge closed the connection at once: it is most likely in use by another session, which it " +
		"serves alone; try again when that session ends"
}

func (e *ClosedAtOnceError) Unwrap() error { return e.Cause }

// closedAtOnce returns err unchanged unless it says the peer ended the connection; a pin mismatch never does.
func closedAtOnce(err error) error {
	var mismatch *entities.PinMismatchError
	if errors.As(err, &mismatch) {
		return err
	}
	if errors.Is(err, io.EOF) || errors.Is(err, io.ErrUnexpectedEOF) || resetByPeer(err) {
		return &ClosedAtOnceError{Cause: err}
	}
	return err
}
