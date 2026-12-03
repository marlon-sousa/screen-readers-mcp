// screenreader-mcp adapters -- the TLS leaf.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: leaf adapter implementing the PinnedDialer seam with crypto/tls: TLS 1.3 only, and the pin in place of
// certificate verification.
// BUILT BY: wiring/wiring.go and cmd/screenreader-mcp/pair.go, as a function value.
// USED BY: adapters/bridge/authenticator.go and adapters/bridge/pairing_probe.go, through the seam.
package bridge

import (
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
	dialer := &tls.Dialer{
		NetDialer: &net.Dialer{Timeout: tlsConnectTimeout},
		Config: &tls.Config{
			MinVersion:         tls.VersionTLS13,
			InsecureSkipVerify: true,
			VerifyConnection: func(state tls.ConnectionState) error {
				if len(state.PeerCertificates) == 0 {
					return errors.New("the bridge presented no certificate")
				}
				return pin.Verify(state.PeerCertificates[0].RawSubjectPublicKeyInfo)
			},
		},
	}
	conn, err := dialer.Dial("tcp", address)
	if err != nil {
		return nil, err
	}
	return &netTransport{conn: conn}, nil
}
