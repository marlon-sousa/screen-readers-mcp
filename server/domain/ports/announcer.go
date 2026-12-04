// screenreader-mcp domain -- the Announcer port (the `interact.announce` feature).
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the `interact.announce` feature: speaking to the human at the reader.
// IMPLEMENTED BY: adapters/bridge/json_lines_client.go.
// USED BY: the announce tool controller.
// HANDED OUT BY: the handshake, only when the reader listed `interact.announce`.
package ports

type Announcer interface {
	Announce(text string) error
}
