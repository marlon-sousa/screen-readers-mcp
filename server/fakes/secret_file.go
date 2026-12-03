// screenreader-mcp fakes -- FakeSecretFile: the SecretFile seam double.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: test double for adapters/credentials/ports/secret_file.go.
// USED BY: adapters/credentials tests.
package fakes

import (
	"io/fs"
	"sync"

	credentialports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/credentials/ports"
)

type FakeSecretFile struct {
	mu       sync.Mutex
	path     string
	content  []byte
	exists   bool
	exposed  bool
	writes   int
	writeErr error
}

var _ credentialports.SecretFile = (*FakeSecretFile)(nil)

// NewFakeSecretFile starts with no file at path.
func NewFakeSecretFile(path string) *FakeSecretFile { return &FakeSecretFile{path: path} }

func (f *FakeSecretFile) SetContent(content string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.content = []byte(content)
	f.exists = true
}

// Expose makes the file readable by other users until a write replaces it.
func (f *FakeSecretFile) Expose() {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.exposed = true
}

func (f *FakeSecretFile) FailWrites(err error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.writeErr = err
}

func (f *FakeSecretFile) Content() (string, bool) {
	f.mu.Lock()
	defer f.mu.Unlock()
	return string(f.content), f.exists
}

func (f *FakeSecretFile) Writes() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.writes
}

func (f *FakeSecretFile) Path() string { return f.path }

func (f *FakeSecretFile) Read() ([]byte, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if !f.exists {
		return nil, &fs.PathError{Op: "open", Path: f.path, Err: fs.ErrNotExist}
	}
	return append([]byte(nil), f.content...), nil
}

func (f *FakeSecretFile) Write(data []byte) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.writeErr != nil {
		return f.writeErr
	}
	f.content = append([]byte(nil), data...)
	f.exists = true
	f.exposed = false
	f.writes++
	return nil
}

func (f *FakeSecretFile) ReadableByOthers() (bool, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.exists && f.exposed, nil
}
