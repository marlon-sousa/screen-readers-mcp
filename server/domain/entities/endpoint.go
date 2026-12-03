// screenreader-mcp domain -- Endpoint: one place a bridge may listen.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: entity, an immutable endpoint value plus the parsing of its `local:<name>` / `tls:<host>:<port>` spelling.
// BUILT BY: config/loader.go, via wiring; the pair controller.
// READ BY: adapters/bridge/endpoint.go, adapters/discovery/local_probe.go and reader_listing.go.
package entities

import (
	"errors"
	"fmt"
	"net"
	"strconv"
	"strings"
)

type TransportKind string

const (
	// TransportLocal is a named pipe on Windows and an AF_UNIX socket on POSIX,
	// addressed by a bare name each platform resolves its own way.
	TransportLocal TransportKind = "local"

	TransportTLS TransportKind = "tls"

	// transportPipeAlias parses as `local` and is never printed, because existing
	// config files still carry it.
	transportPipeAlias = "pipe"

	// transportTCPRemoved is refused by name, so an old config file says what replaced it.
	transportTCPRemoved = "tcp"

	minTLSPort = 1024
	maxTLSPort = 65535
)

// ErrPlainTCPRemoved is what a `tcp:` endpoint now parses to.
var ErrPlainTCPRemoved = errors.New("plain TCP is no longer a transport: a bridge on a network is reached " +
	"over tls:<host>:<port>, with a pin and a credential, which `screenreader-mcp pair` writes for you")

// Endpoint's Pin and Credential are set only for TLS, and only by a configuration file.
type Endpoint struct {
	Kind       TransportKind
	Address    string
	Pin        KeyPin
	Credential string
}

// ParseEndpoint splits on the first colon only, because a TLS address carries its own.
func ParseEndpoint(spec string) (Endpoint, error) {
	kind, address, found := strings.Cut(spec, ":")
	if !found || address == "" {
		return Endpoint{}, fmt.Errorf("endpoint %q: want local:<name> or tls:<host>:<port>", spec)
	}
	switch kind {
	case string(TransportLocal), transportPipeAlias:
		return Endpoint{Kind: TransportLocal, Address: address}, nil
	case string(TransportTLS):
		if err := checkTLSAddress(address); err != nil {
			return Endpoint{}, fmt.Errorf("endpoint %q: %w", spec, err)
		}
		return Endpoint{Kind: TransportTLS, Address: address}, nil
	case transportTCPRemoved:
		return Endpoint{}, fmt.Errorf("endpoint %q: %w", spec, ErrPlainTCPRemoved)
	default:
		return Endpoint{}, fmt.Errorf("endpoint %q: unknown transport %q", spec, kind)
	}
}

// checkTLSAddress accepts a name, an IPv4 address or a bracketed IPv6 address, never an unspecified one, and a
// port of decimal digits from 1024 to 65535.
func checkTLSAddress(address string) error {
	host, port, err := net.SplitHostPort(address)
	if err != nil {
		return fmt.Errorf("tls needs <host>:<port>, with an IPv6 host in brackets: %w", err)
	}
	if host == "" {
		return errors.New("tls needs a host")
	}
	if strings.ContainsAny(host, " \t#/\\") {
		return fmt.Errorf("host %q is not a name or an address", host)
	}
	ip := net.ParseIP(host)
	if strings.HasPrefix(address, "[") && (ip == nil || ip.To4() != nil) {
		return fmt.Errorf("host %q: brackets are only for an IPv6 address", host)
	}
	if ip != nil && ip.IsUnspecified() {
		return fmt.Errorf("host %s is a bind address, not one a server can dial", host)
	}
	if port == "" || strings.Trim(port, "0123456789") != "" {
		return fmt.Errorf("port %q: want decimal digits", port)
	}
	number, err := strconv.Atoi(port)
	if err != nil || number < minTLSPort || number > maxTLSPort {
		return fmt.Errorf("port %s: want a number from %d to %d", port, minTLSPort, maxTLSPort)
	}
	return nil
}

func (e Endpoint) String() string { return string(e.Kind) + ":" + e.Address }

// IsBareName rejects both path separators on every host, so one config file
// gets the same answer on Windows and on macOS.
func IsBareName(address string) bool {
	return address != "" && !strings.ContainsAny(address, `/\`)
}
