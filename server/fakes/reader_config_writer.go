// screenreader-mcp fakes -- FakeReaderConfigWriter: the ReaderConfigWriter port double.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: test double for domain/ports/reader_config_writer.go, an in-memory user file.
// USED BY: the pair and unpair controller tests.
package fakes

import (
	"sync"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

const FakeUserFileLocation = "/home/someone/.config/screenreader-mcp/readers.json"

type FakeReaderConfigWriter struct {
	mu      sync.Mutex
	readers []entities.ConfiguredReader
	writes  int
}

var _ ports.ReaderConfigWriter = (*FakeReaderConfigWriter)(nil)

func NewFakeReaderConfigWriter(readers ...entities.ConfiguredReader) *FakeReaderConfigWriter {
	return &FakeReaderConfigWriter{readers: readers}
}

func (f *FakeReaderConfigWriter) All() []entities.ConfiguredReader {
	f.mu.Lock()
	defer f.mu.Unlock()
	return append([]entities.ConfiguredReader(nil), f.readers...)
}

func (f *FakeReaderConfigWriter) Writes() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.writes
}

func (f *FakeReaderConfigWriter) Location() string { return FakeUserFileLocation }

func (f *FakeReaderConfigWriter) Reader(name string) (entities.ConfiguredReader, bool, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	for _, reader := range f.readers {
		if reader.Name == name {
			return reader, true, nil
		}
	}
	return entities.ConfiguredReader{}, false, nil
}

func (f *FakeReaderConfigWriter) Put(reader entities.ConfiguredReader) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.writes++
	for i, existing := range f.readers {
		if existing.Name == reader.Name {
			f.readers[i] = reader
			return nil
		}
	}
	f.readers = append(f.readers, reader)
	return nil
}

func (f *FakeReaderConfigWriter) Remove(name string) (bool, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	for i, existing := range f.readers {
		if existing.Name == name {
			f.writes++
			f.readers = append(f.readers[:i], f.readers[i+1:]...)
			return true, nil
		}
	}
	return false, nil
}
