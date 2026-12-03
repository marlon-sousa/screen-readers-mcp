// screenreader-mcp config -- Loader: the layered endpoint set.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter implementing the EndpointSource port by layering the embedded defaults, the user's readers.json, an
// optional --config file, and --reader flags.
// BUILT BY: wiring/wiring.go, from the parsed flags.
// USED BY: the connection controller, for list_readers and connect_reader.
package config

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"os"
	"strings"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

// A reader added here is also policed by name in the agent-visible surface by adapters/mcp/surface_text_test.go.
//
//go:embed defaults.json
var defaultsJSON []byte

// DefaultsJSON returns a copy, so a caller cannot scribble on package state.
func DefaultsJSON() []byte {
	out := make([]byte, len(defaultsJSON))
	copy(out, defaultsJSON)
	return out
}

type FileReader func(path string) ([]byte, error)

type document struct {
	Readers []documentReader `json:"readers"`
}

type documentReader struct {
	Name      string          `json:"name"`
	Endpoints []endpointEntry `json:"endpoints"`
}

// endpointEntry is written as a bare string when it is only an address, which is every local endpoint.
type endpointEntry struct {
	Address    string `json:"address"`
	Pin        string `json:"pin,omitempty"`
	Credential string `json:"credential,omitempty"`
}

func (e *endpointEntry) UnmarshalJSON(raw []byte) error {
	var address string
	if err := json.Unmarshal(raw, &address); err == nil {
		*e = endpointEntry{Address: address}
		return nil
	}
	type plain endpointEntry
	var object plain
	if err := json.Unmarshal(raw, &object); err != nil {
		return fmt.Errorf("an endpoint is a string, or an object with address, pin and credential")
	}
	*e = endpointEntry(object)
	return nil
}

func (e endpointEntry) MarshalJSON() ([]byte, error) {
	type plain endpointEntry
	if e.Pin == "" && e.Credential == "" {
		return json.Marshal(e.Address)
	}
	return json.Marshal(plain(e))
}

type Options struct {
	// ConfigPath empty means no config file.
	ConfigPath string

	// UserFile nil means no user layer; a UserFile whose file does not exist adds nothing.
	UserFile *UserFile

	ReaderFlags []string

	ReadFile FileReader
}

// Loader is resolved once at construction, so a bad config file fails before the server serves anything.
type Loader struct {
	readers []entities.ConfiguredReader
}

var _ ports.EndpointSource = (*Loader)(nil)

// Load replaces per reader rather than merging endpoint lists, so a higher layer can remove a shipped default; order is preserved.
func Load(opts Options) (*Loader, error) {
	readFile := opts.ReadFile
	if readFile == nil {
		readFile = os.ReadFile
	}

	var defaults document
	if err := json.Unmarshal(defaultsJSON, &defaults); err != nil {
		return nil, fmt.Errorf("embedded defaults: %w", err)
	}
	readers, err := toReaders(defaults)
	if err != nil {
		return nil, fmt.Errorf("embedded defaults: %w", err)
	}

	if opts.UserFile != nil {
		fromUser, err := opts.UserFile.Readers()
		if err != nil {
			return nil, err
		}
		for _, reader := range fromUser {
			readers = replaceReader(readers, reader)
		}
	}

	if opts.ConfigPath != "" {
		raw, err := readFile(opts.ConfigPath)
		if err != nil {
			return nil, fmt.Errorf("reading %s: %w", opts.ConfigPath, err)
		}
		var fromFile document
		if err := json.Unmarshal(raw, &fromFile); err != nil {
			return nil, fmt.Errorf("%s: %w", opts.ConfigPath, err)
		}
		overrides, err := toReaders(fromFile)
		if err != nil {
			return nil, fmt.Errorf("%s: %w", opts.ConfigPath, err)
		}
		for _, reader := range overrides {
			readers = replaceReader(readers, reader)
		}
	}

	fromFlags, err := readersFromFlags(opts.ReaderFlags)
	if err != nil {
		return nil, err
	}
	for _, reader := range fromFlags {
		readers = replaceReader(readers, reader)
	}

	return &Loader{readers: readers}, nil
}

// Readers returns a copy, because the order is load-bearing.
func (l *Loader) Readers() []entities.ConfiguredReader {
	out := make([]entities.ConfiguredReader, len(l.readers))
	copy(out, l.readers)
	return out
}

func toReaders(doc document) ([]entities.ConfiguredReader, error) {
	readers := make([]entities.ConfiguredReader, 0, len(doc.Readers))
	for _, entry := range doc.Readers {
		if entry.Name == "" {
			return nil, fmt.Errorf("a reader has no name")
		}
		if len(entry.Endpoints) == 0 {
			return nil, fmt.Errorf("reader %q has no endpoints", entry.Name)
		}
		endpoints := make([]entities.Endpoint, 0, len(entry.Endpoints))
		for _, declared := range entry.Endpoints {
			endpoint, err := toEndpoint(declared)
			if err != nil {
				return nil, fmt.Errorf("reader %q: %w", entry.Name, err)
			}
			endpoints = append(endpoints, endpoint)
		}
		readers = append(readers, entities.ConfiguredReader{Name: entry.Name, Endpoints: endpoints})
	}
	return readers, nil
}

// toEndpoint refuses a TLS endpoint without its pin and credential now, rather than when an agent connects.
func toEndpoint(declared endpointEntry) (entities.Endpoint, error) {
	endpoint, err := entities.ParseEndpoint(declared.Address)
	if err != nil {
		return entities.Endpoint{}, err
	}
	switch endpoint.Kind {
	case entities.TransportTLS:
		if declared.Pin == "" || declared.Credential == "" {
			return entities.Endpoint{}, fmt.Errorf("endpoint %s: a tls endpoint needs a pin and a credential; "+
				"`screenreader-mcp pair` writes both", endpoint)
		}
		pin, err := entities.ParseKeyPin(declared.Pin)
		if err != nil {
			return entities.Endpoint{}, fmt.Errorf("endpoint %s: %w", endpoint, err)
		}
		endpoint.Pin = pin
		endpoint.Credential = declared.Credential
	default:
		if declared.Pin != "" || declared.Credential != "" {
			return entities.Endpoint{}, fmt.Errorf("endpoint %s: only a tls endpoint carries a pin or a credential; "+
				"the operating system protects a local one", endpoint)
		}
	}
	return endpoint, nil
}

// fromReader spells a reader the way toReaders reads it back.
func fromReader(reader entities.ConfiguredReader) documentReader {
	entries := make([]endpointEntry, 0, len(reader.Endpoints))
	for _, endpoint := range reader.Endpoints {
		entries = append(entries, endpointEntry{
			Address:    endpoint.String(),
			Pin:        endpoint.Pin.String(),
			Credential: endpoint.Credential,
		})
	}
	return documentReader{Name: reader.Name, Endpoints: entries}
}

// readersFromFlags adds each repeated name's endpoint to that reader in flag order; the flag layer then replaces the reader whole.
func readersFromFlags(flags []string) ([]entities.ConfiguredReader, error) {
	var order []string
	byName := map[string][]entities.Endpoint{}

	for _, flag := range flags {
		name, spec, found := strings.Cut(flag, "=")
		if !found || name == "" || spec == "" {
			return nil, fmt.Errorf("--reader %q: want name=spec, e.g. nvda=local:nvdaMcpBridge", flag)
		}
		endpoint, err := entities.ParseEndpoint(spec)
		if err != nil {
			return nil, fmt.Errorf("--reader %q: %w", flag, err)
		}
		if endpoint.Kind == entities.TransportTLS {
			return nil, fmt.Errorf("--reader %q: a tls endpoint cannot be declared on the command line, which "+
				"has no room for its pin or credential and shows up in process listings; run "+
				"`screenreader-mcp pair` instead", flag)
		}
		if _, seen := byName[name]; !seen {
			order = append(order, name)
		}
		byName[name] = append(byName[name], endpoint)
	}

	readers := make([]entities.ConfiguredReader, 0, len(order))
	for _, name := range order {
		readers = append(readers, entities.ConfiguredReader{Name: name, Endpoints: byName[name]})
	}
	return readers, nil
}

// replaceReader keeps the replaced reader's position, so an override does not reorder `list_readers`.
func replaceReader(readers []entities.ConfiguredReader, override entities.ConfiguredReader) []entities.ConfiguredReader {
	for i, existing := range readers {
		if existing.Name == override.Name {
			readers[i] = override
			return readers
		}
	}
	return append(readers, override)
}
