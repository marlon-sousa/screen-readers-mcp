//go:build windows

// screenreader-mcp adapters -- the Windows half of recognising a door closed at once.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter helper naming the Winsock errors a peer's close produces.
// USED BY: closed_at_once.go.
package bridge

import (
	"errors"
	"syscall"
)

// resetByPeer: Go 1.26 on Windows 11 reports a listener that closes before reading the ClientHello as
// WSAECONNABORTED, and one that closes later or with linger 0 as WSAECONNRESET; errors.Is(err, syscall.ECONNRESET)
// is false for both.
func resetByPeer(err error) bool {
	return errors.Is(err, syscall.WSAECONNRESET) || errors.Is(err, syscall.WSAECONNABORTED)
}
