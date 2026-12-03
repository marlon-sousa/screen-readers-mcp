// screenreader-mcp adapters -- tests for closed_at_once.go, through the TLS leaf against real loopback listeners.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package bridge_test

import (
	"crypto/tls"
	"errors"
	"net"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/bridge"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

// doorway accepts every connection and hands it to answer, which never completes a handshake.
func doorway(t *testing.T, answer func(net.Conn)) string {
	t.Helper()
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("listening: %v", err)
	}
	t.Cleanup(func() { _ = listener.Close() })
	go func() {
		for {
			conn, err := listener.Accept()
			if err != nil {
				return
			}
			go answer(conn)
		}
	}()
	return listener.Addr().String()
}

func TestABridgeThatClosesBeforeTheHandshakeIsReportedAsInUse(t *testing.T) {
	for name, answer := range map[string]func(net.Conn){
		"at once": func(conn net.Conn) { _ = conn.Close() },
		"after reading the hello": func(conn net.Conn) {
			_, _ = conn.Read(make([]byte, 4096))
			_ = conn.Close()
		},
		"with a reset": func(conn net.Conn) {
			_ = conn.(*net.TCPConn).SetLinger(0)
			_ = conn.Close()
		},
	} {
		t.Run(name, func(t *testing.T) {
			address := doorway(t, answer)

			_, err := bridge.DialPinned(address, testsupport.NewIdentity(t).Pin)

			var closed *bridge.ClosedAtOnceError
			if !errors.As(err, &closed) {
				t.Fatalf("err = %v (%T), want the bridge reported as closing at once", err, err)
			}
			if !strings.Contains(err.Error(), "most likely in use by another session") {
				t.Errorf("error %q does not say the bridge is most likely in use", err)
			}
		})
	}
}

func TestAPinMismatchIsNeverReportedAsInUse(t *testing.T) {
	identity := testsupport.NewIdentity(t)
	listener, err := tls.Listen("tcp", "127.0.0.1:0", &tls.Config{
		MinVersion:   tls.VersionTLS13,
		Certificates: []tls.Certificate{identity.Certificate},
	})
	if err != nil {
		t.Fatalf("listening: %v", err)
	}
	t.Cleanup(func() { _ = listener.Close() })
	go func() {
		for {
			conn, err := listener.Accept()
			if err != nil {
				return
			}
			go func() { _ = conn.(*tls.Conn).Handshake(); _ = conn.Close() }()
		}
	}()

	_, err = bridge.DialPinned(listener.Addr().String(), testsupport.NewIdentity(t).Pin)

	var mismatch *entities.PinMismatchError
	var closed *bridge.ClosedAtOnceError
	if !errors.As(err, &mismatch) || errors.As(err, &closed) {
		t.Errorf("err = %v, want a pin mismatch and nothing else", err)
	}
}

func TestNoListenerIsNotReportedAsInUse(t *testing.T) {
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("listening: %v", err)
	}
	address := listener.Addr().String()
	_ = listener.Close()

	_, err = bridge.DialPinned(address, testsupport.NewIdentity(t).Pin)

	var closed *bridge.ClosedAtOnceError
	if err == nil || errors.As(err, &closed) {
		t.Errorf("err = %v, want a connection that never opened", err)
	}
}
