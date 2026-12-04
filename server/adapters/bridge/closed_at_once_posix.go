//go:build !windows

// screenreader-mcp adapters -- the POSIX half of recognising a door closed at once.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter helper naming the errno values a peer's close produces.
// USED BY: closed_at_once.go.
package bridge

import (
	"errors"
	"syscall"
)

// resetByPeer includes EPIPE because the ClientHello can be written after the peer's reset arrived.
func resetByPeer(err error) bool {
	return errors.Is(err, syscall.ECONNRESET) || errors.Is(err, syscall.ECONNABORTED) ||
		errors.Is(err, syscall.EPIPE)
}
