// screenreader-mcp testsupport -- a fake bridge behind real TLS and the authenticate preamble.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: test scaffolding: a loopback TLS 1.3 listener with a throwaway P-256 identity that answers the preamble and
// then hands the connection to a FakeBridge.
// USED BY: the integration tier and the MCP harness.
package testsupport

import (
	"bufio"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/json"
	"math/big"
	"net"
	"sync"
	"testing"
	"time"

	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

// DefaultTLSPassword is what a TLSBridge accepts when its options name none.
const DefaultTLSPassword = "correct horse battery staple"

type TLSOptions struct {
	// Password empty means DefaultTLSPassword.
	Password string

	// Refusal, when set, answers every correct password with it, as a busy bridge does.
	Refusal *wire.Refused
}

type TLSBridge struct {
	// Endpoint carries this bridge's pin, and the credential name "nvda".
	Endpoint entities.Endpoint

	Password string

	mu        sync.Mutex
	attempts  []string
	connected int
}

// Identity is a throwaway key and a self-signed certificate over it, with the pin a server would pair.
type Identity struct {
	Certificate tls.Certificate
	Pin         entities.KeyPin
}

func NewIdentity(t testing.TB) Identity {
	t.Helper()
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatalf("generating a key: %v", err)
	}
	template := &x509.Certificate{
		SerialNumber: big.NewInt(1),
		Subject:      pkix.Name{CommonName: "screenreader-mcp test bridge"},
		NotBefore:    time.Now().Add(-time.Hour),
		NotAfter:     time.Now().Add(time.Hour),
	}
	der, err := x509.CreateCertificate(rand.Reader, template, template, &key.PublicKey, key)
	if err != nil {
		t.Fatalf("self-signing: %v", err)
	}
	spki, err := x509.MarshalPKIXPublicKey(&key.PublicKey)
	if err != nil {
		t.Fatalf("encoding the public key: %v", err)
	}
	return Identity{
		Certificate: tls.Certificate{Certificate: [][]byte{der}, PrivateKey: key},
		Pin:         entities.PinOf(spki),
	}
}

func ListenTLS(t testing.TB, fake *FakeBridge, options TLSOptions) *TLSBridge {
	t.Helper()
	identity := NewIdentity(t)
	password := options.Password
	if password == "" {
		password = DefaultTLSPassword
	}

	listener, err := tls.Listen("tcp", "127.0.0.1:0", &tls.Config{
		MinVersion:   tls.VersionTLS13,
		Certificates: []tls.Certificate{identity.Certificate},
	})
	if err != nil {
		t.Fatalf("listening on loopback: %v", err)
	}
	t.Cleanup(func() { _ = listener.Close() })

	endpoint := Endpoint(t, "tls:"+listener.Addr().String())
	endpoint.Pin = identity.Pin
	endpoint.Credential = "nvda"
	bridge := &TLSBridge{Endpoint: endpoint, Password: password}

	go func() {
		for {
			conn, err := listener.Accept()
			if err != nil {
				return
			}
			go bridge.serve(conn, fake, options.Refusal)
		}
	}()
	return bridge
}

// Attempts is every password an authenticate line carried, in order.
func (b *TLSBridge) Attempts() []string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return append([]string(nil), b.attempts...)
}

func (b *TLSBridge) Connections() int {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.connected
}

func (b *TLSBridge) serve(conn net.Conn, fake *FakeBridge, refusal *wire.Refused) {
	b.mu.Lock()
	b.connected++
	b.mu.Unlock()
	answerPreamble(conn, fake, b.Password, refusal, func(password string) {
		b.mu.Lock()
		defer b.mu.Unlock()
		b.attempts = append(b.attempts, password)
	})
}

// ConnectThroughPreamble is Connect behind the authenticate preamble, for the layers above the TLS leaf.
func (b *FakeBridge) ConnectThroughPreamble(password string, refusal *wire.Refused) adapterports.Transport {
	client, server := net.Pipe()
	go answerPreamble(server, b, password, refusal, func(string) {})
	return &connTransport{conn: client}
}

// answerPreamble refuses a wrong password before it considers the refusal, as a bridge must for busy.
func answerPreamble(conn net.Conn, fake *FakeBridge, password string, refusal *wire.Refused, record func(string)) {
	reader := bufio.NewReader(conn)
	line, err := reader.ReadBytes('\n')
	if err != nil {
		_ = conn.Close()
		return
	}
	var request wire.AuthenticateRequest
	if json.Unmarshal(line, &request) != nil || request.Type != "authenticate" {
		_ = conn.Close()
		return
	}
	record(request.Password)

	var answer any = wire.Authenticated{Type: "authenticated"}
	switch {
	case request.Password != password:
		answer = wire.Refused{Type: "refused", Reason: "wrong-password", Message: "Wrong password."}
	case refusal != nil:
		answer = *refusal
	}
	encoded, _ := json.Marshal(answer)
	if _, err := conn.Write(append(encoded, '\n')); err != nil {
		_ = conn.Close()
		return
	}
	if _, refused := answer.(wire.Refused); refused {
		_ = conn.Close()
		return
	}
	fake.Serve(&bufferedConn{Conn: conn, reader: reader})
}

// bufferedConn keeps whatever the preamble's reader buffered past the authenticate line.
type bufferedConn struct {
	net.Conn
	reader *bufio.Reader
}

func (c *bufferedConn) Read(p []byte) (int, error) { return c.reader.Read(p) }
