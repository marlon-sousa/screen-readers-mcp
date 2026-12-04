// screenreader-mcp adapters -- the SecretFile seam.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter seam between adapters, invisible to the domain: one file that holds secrets.
// IMPLEMENTED BY: adapters/credentials/os_secret_file.go, and fakes/secret_file.go.
// USED BY: adapters/credentials/store.go.
package ports

type SecretFile interface {
	// Read's error satisfies errors.Is(err, fs.ErrNotExist) when there is no file.
	Read() ([]byte, error)

	// Write replaces the whole file at once, readable only by its owner.
	Write(data []byte) error

	// ReadableByOthers is false when there is no file.
	ReadableByOthers() (bool, error)

	Path() string
}
