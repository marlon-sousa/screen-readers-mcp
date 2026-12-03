// screenreader-mcp domain -- tests for pairing_string.go, driven by the shared vectors.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package entities_test

import (
	"net"
	"strconv"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

func TestParsePairingStringAcceptsEveryValidSharedVector(t *testing.T) {
	for _, vector := range loadTLSVectors(t).PairingStrings.Valid {
		t.Run(vector.PairingString, func(t *testing.T) {
			endpoint, err := entities.ParsePairingString(vector.PairingString)
			if err != nil {
				t.Fatalf("ParsePairingString: %v", err)
			}
			if endpoint.String() != vector.Endpoint {
				t.Errorf("endpoint = %s, want %s", endpoint, vector.Endpoint)
			}
			host, port, err := net.SplitHostPort(endpoint.Address)
			if err != nil {
				t.Fatalf("the parsed address does not split: %v", err)
			}
			if host != vector.Host || port != strconv.Itoa(vector.Port) {
				t.Errorf("host, port = %s, %s; want %s, %d", host, port, vector.Host, vector.Port)
			}
			if endpoint.Pin.String() != vector.Pin {
				t.Errorf("pin = %s, want %s", endpoint.Pin, vector.Pin)
			}
			if endpoint.Kind != entities.TransportTLS || endpoint.Credential != "" {
				t.Errorf("endpoint = %+v, want a TLS endpoint with no credential", endpoint)
			}
		})
	}
}

func TestParsePairingStringRefusesEveryInvalidSharedVector(t *testing.T) {
	for _, vector := range loadTLSVectors(t).PairingStrings.Invalid {
		t.Run(vector.Reason, func(t *testing.T) {
			if _, err := entities.ParsePairingString(vector.PairingString); err == nil {
				t.Errorf("ParsePairingString(%q) succeeded; it must be refused because %s",
					vector.PairingString, vector.Reason)
			}
		})
	}
}

func TestParsePairingStringIgnoresSurroundingWhitespaceFromACopy(t *testing.T) {
	vector := loadTLSVectors(t).PairingStrings.Valid[0]
	if _, err := entities.ParsePairingString("  " + vector.PairingString + "\r\n"); err != nil {
		t.Errorf("a pasted string with a trailing newline was refused: %v", err)
	}
}
