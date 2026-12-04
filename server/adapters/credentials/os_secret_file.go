// screenreader-mcp adapters -- OSSecretFile: the SecretFile leaf.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: leaf adapter implementing the SecretFile seam over a real file.
// BUILT BY: wiring/wiring.go and cmd/screenreader-mcp/pair.go.
// USED BY: adapters/credentials/store.go, through the seam.
package credentials

import (
	"os"
	"path/filepath"
	"runtime"

	credentialports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/credentials/ports"
)

type OSSecretFile struct {
	path string
}

var _ credentialports.SecretFile = (*OSSecretFile)(nil)

func NewOSSecretFile(path string) *OSSecretFile { return &OSSecretFile{path: path} }

func (f *OSSecretFile) Path() string { return f.path }

func (f *OSSecretFile) Read() ([]byte, error) { return os.ReadFile(f.path) }

// Write renames a fully written temporary file into place, so a crash leaves the old file or the new, never half.
func (f *OSSecretFile) Write(data []byte) error {
	dir := filepath.Dir(f.path)
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return err
	}
	temporary, err := os.CreateTemp(dir, filepath.Base(f.path)+".*.tmp")
	if err != nil {
		return err
	}
	defer os.Remove(temporary.Name())
	if err := temporary.Chmod(0o600); err != nil {
		temporary.Close()
		return err
	}
	if _, err := temporary.Write(data); err != nil {
		temporary.Close()
		return err
	}
	if err := temporary.Sync(); err != nil {
		temporary.Close()
		return err
	}
	if err := temporary.Close(); err != nil {
		return err
	}
	return os.Rename(temporary.Name(), f.path)
}

// ReadableByOthers is always false on Windows, where the file inherits the user profile's own access list.
func (f *OSSecretFile) ReadableByOthers() (bool, error) {
	info, err := os.Stat(f.path)
	if os.IsNotExist(err) {
		return false, nil
	}
	if err != nil {
		return false, err
	}
	if runtime.GOOS == "windows" {
		return false, nil
	}
	return info.Mode().Perm()&0o077 != 0, nil
}
