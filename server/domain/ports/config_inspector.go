// screenreader-mcp domain -- the ConfigInspector port (the `query.config` feature).
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the `query.config` feature: reading the reader's configuration.
// IMPLEMENTED BY: adapters/bridge/json_lines_client.go.
// USED BY: the get_config tool controller.
// HANDED OUT BY: the handshake, only when the reader listed `query.config`.
package ports

import "encoding/json"

// ConfigInspector treats key paths and values as opaque; values round-trip byte for byte.
type ConfigInspector interface {
	GetConfig(keyPath []string) (json.RawMessage, error)
}
