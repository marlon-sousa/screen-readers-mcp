// screenreader-mcp domain -- the LogLevelSetter port (the `controlScreenReader.logLevel` feature).
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the `controlScreenReader.logLevel` feature: changing how much the reader logs this session.
// IMPLEMENTED BY: adapters/bridge/json_lines_client.go.
// USED BY: the set_log_level tool controller.
// HANDED OUT BY: the handshake, only when the reader listed `controlScreenReader.logLevel`.
package ports

type LogLevelResult struct {
	Level    string `json:"level"`
	Previous string `json:"previous"`
}

type LogLevelSetter interface {
	// SetLogLevel works forwards only; records never emitted cannot be recovered.
	SetLogLevel(level string) (LogLevelResult, error)
}
