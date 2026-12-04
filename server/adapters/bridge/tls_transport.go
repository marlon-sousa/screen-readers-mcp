// screenreader-mcp adapters -- the TLS leaf.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: leaf adapter implementing the PinnedDialer seam with crypto/tls: TLS 1.3 only, and the pin in place of
// certificate verification.
// BUILT BY: wiring/wiring.go and cmd/screenreader-mcp/pair.go, as a function value.
// USED BY: adapters/bridge/authenticator.go and adapters/bridge/pairing_probe.go, through the seam.
package bridge

import (
	"context"
	"crypto/tls"
	"errors"
	"net"
	"time"

	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

// tlsConnectTimeout covers TCP and the handshake together; a bridge on another network answers slower than a pipe.
const tlsConnectTimeout = 10 * time.Second

var _ adapterports.PinnedDialer = DialPinned

// DialPinned's InsecureSkipVerify turns off only the certificate-authority check; the pin replaces it.
func DialPinned(address string, pin entities.KeyPin) (adapterports.Transport, error) {
	ctx, cancel := context.WithTimeout(context.Background(), tlsConnectTimeout)
	defer cancel()

	raw, err := (&net.Dialer{}).DialContext(ctx, "tcp", address)
	if err != nil {
		// macOS on GitHub's macos-latest runner, Go 1.26, fails the connect itself with ECONNRESET when the listener
		// accepts and resets at once; a refused connection is not a reset, so it still moves on.
		if resetByPeer(err) {
			return nil, &ClosedAtOnceError{Cause: err}
		}
		return nil, err
	}
	conn := tls.Client(raw, &tls.Config{
		MinVersion:         tls.VersionTLS13,
		InsecureSkipVerify: true,
		VerifyConnection: func(state tls.ConnectionState) error {
			if len(state.PeerCertificates) == 0 {
				return errors.New("the bridge presented no certificate")
			}
			return pin.Verify(state.PeerCertificates[0].RawSubjectPublicKeyInfo)
		},
	})
	if err := conn.HandshakeContext(ctx); err != nil {
		_ = raw.Close()
		return nil, closedAtOnce(err)
	}
	return &netTransport{conn: conn}, nil
}
