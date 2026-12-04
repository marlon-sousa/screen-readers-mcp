// screenreader-mcp config -- UserFile: the person's own readers.json.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter implementing the ReaderConfigWriter port over readers.json in the user configuration directory, and
// the layer Load reads from it.
// BUILT BY: wiring/wiring.go and cmd/screenreader-mcp/pair.go.
// USED BY: Load, and the pair and unpair controllers.
package config

import (
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

const (
	userDirName      = "screenreader-mcp"
	userFileName     = "readers.json"
	credentialsName  = "credentials.json"
	ownerOnlyFile    = 0o600
	ownerOnlyDirMode = 0o700
)

// UserDir is the operating system's per-user configuration directory, with this program's own folder in it.
func UserDir() (string, error) {
	base, err := os.UserConfigDir()
	if err != nil {
		return "", fmt.Errorf("this machine has no user configuration directory: %w", err)
	}
	return filepath.Join(base, userDirName), nil
}

// CredentialsPath is beside readers.json and never inside it, so a copied reader file carries no password.
func CredentialsPath(dir string) string { return filepath.Join(dir, credentialsName) }

type UserFile struct {
	path string
}

var _ ports.ReaderConfigWriter = (*UserFile)(nil)

func NewUserFile(dir string) *UserFile {
	return &UserFile{path: filepath.Join(dir, userFileName)}
}

func (f *UserFile) Location() string { return f.path }

// Readers is empty, without an error, when there is no file.
func (f *UserFile) Readers() ([]entities.ConfiguredReader, error) {
	raw, err := os.ReadFile(f.path)
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, fmt.Errorf("reading %s: %w", f.path, err)
	}
	var doc document
	if err := json.Unmarshal(raw, &doc); err != nil {
		return nil, fmt.Errorf("%s: %w", f.path, err)
	}
	readers, err := toReaders(doc)
	if err != nil {
		return nil, fmt.Errorf("%s: %w", f.path, err)
	}
	return readers, nil
}

func (f *UserFile) Reader(name string) (entities.ConfiguredReader, bool, error) {
	readers, err := f.Readers()
	if err != nil {
		return entities.ConfiguredReader{}, false, err
	}
	for _, reader := range readers {
		if reader.Name == name {
			return reader, true, nil
		}
	}
	return entities.ConfiguredReader{}, false, nil
}

func (f *UserFile) Put(reader entities.ConfiguredReader) error {
	top, entries, err := f.readRaw()
	if err != nil {
		return err
	}
	encoded, err := json.Marshal(fromReader(reader))
	if err != nil {
		return err
	}
	if index := indexOf(entries, reader.Name); index >= 0 {
		entries[index] = encoded
	} else {
		entries = append(entries, encoded)
	}
	return f.writeRaw(top, entries)
}

func (f *UserFile) Remove(name string) (bool, error) {
	top, entries, err := f.readRaw()
	if err != nil {
		return false, err
	}
	index := indexOf(entries, name)
	if index < 0 {
		return false, nil
	}
	entries = append(entries[:index], entries[index+1:]...)
	return true, f.writeRaw(top, entries)
}

// readRaw keeps every entry and every top-level key as the person wrote them, decoding only reader names.
func (f *UserFile) readRaw() (map[string]json.RawMessage, []json.RawMessage, error) {
	top := map[string]json.RawMessage{}
	raw, err := os.ReadFile(f.path)
	if errors.Is(err, fs.ErrNotExist) {
		return top, nil, nil
	}
	if err != nil {
		return nil, nil, fmt.Errorf("reading %s: %w", f.path, err)
	}
	if err := json.Unmarshal(raw, &top); err != nil {
		return nil, nil, fmt.Errorf("%s: %w", f.path, err)
	}
	if top == nil {
		top = map[string]json.RawMessage{}
	}
	var entries []json.RawMessage
	if existing, ok := top["readers"]; ok {
		if err := json.Unmarshal(existing, &entries); err != nil {
			return nil, nil, fmt.Errorf("%s: readers: %w", f.path, err)
		}
	}
	return top, entries, nil
}

func (f *UserFile) writeRaw(top map[string]json.RawMessage, entries []json.RawMessage) error {
	if entries == nil {
		entries = []json.RawMessage{}
	}
	readers, err := json.Marshal(entries)
	if err != nil {
		return err
	}
	top["readers"] = readers
	encoded, err := json.MarshalIndent(top, "", "\t")
	if err != nil {
		return err
	}
	if err := writeOwnerOnly(f.path, append(encoded, '\n')); err != nil {
		return fmt.Errorf("writing %s: %w", f.path, err)
	}
	return nil
}

func indexOf(entries []json.RawMessage, name string) int {
	for i, entry := range entries {
		var named struct {
			Name string `json:"name"`
		}
		if json.Unmarshal(entry, &named) == nil && named.Name == name {
			return i
		}
	}
	return -1
}

// writeOwnerOnly renames a fully written temporary file into place, so a crash leaves the old file or the new.
func writeOwnerOnly(path string, data []byte) error {
	dir := filepath.Dir(path)
	if err := os.MkdirAll(dir, ownerOnlyDirMode); err != nil {
		return err
	}
	temporary, err := os.CreateTemp(dir, filepath.Base(path)+".*.tmp")
	if err != nil {
		return err
	}
	defer os.Remove(temporary.Name())
	if err := temporary.Chmod(ownerOnlyFile); err != nil {
		temporary.Close()
		return err
	}
	if _, err := temporary.Write(data); err != nil {
		temporary.Close()
		return err
	}
	if err := temporary.Close(); err != nil {
		return err
	}
	return os.Rename(temporary.Name(), path)
}
