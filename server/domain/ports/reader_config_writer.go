// screenreader-mcp domain -- the ReaderConfigWriter port.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the readers a person keeps in their own configuration file, read and rewritten one at a time.
// IMPLEMENTED BY: config/user_file.go, and fakes/reader_config_writer.go.
// USED BY: the pair and unpair controllers.
package ports

import "github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"

type ReaderConfigWriter interface {
	// Reader's bool is false when the file holds no reader of that name, or there is no file.
	Reader(name string) (entities.ConfiguredReader, bool, error)

	// Put replaces a reader of the same name in place, or appends, and leaves every other entry as it was.
	Put(reader entities.ConfiguredReader) error

	// Remove's bool is false when there was nothing to remove.
	Remove(name string) (bool, error)

	Location() string
}
