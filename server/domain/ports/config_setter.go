// screenreader-mcp domain -- the ConfigSetter port (the `controlScreenReader.config` feature).
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the `controlScreenReader.config` feature: changing the reader's configuration for the session.
// IMPLEMENTED BY: adapters/bridge/json_lines_client.go.
// USED BY: the set_config tool controller.
// HANDED OUT BY: the handshake, only when the reader listed `controlScreenReader.config`.
package ports

import "encoding/json"

type ConfigSetter interface {
	// SetConfig returns what the reader now holds, which a reader may have normalised.
	SetConfig(keyPath []string, value json.RawMessage) (json.RawMessage, error)
}
