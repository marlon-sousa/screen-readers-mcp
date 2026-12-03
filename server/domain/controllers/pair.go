// screenreader-mcp domain -- Pair: a person trusts a bridge on another machine.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: controller for the `pair` use case: check the pinned key, prove the password, name the reader, and write
// the reader and its credential.
// BUILT BY: cmd/screenreader-mcp/pair.go.
// USED BY: the `pair` subcommand, run by a person in a terminal and never by an MCP tool.
package controllers

import (
	"errors"
	"fmt"
	"strings"
	"unicode"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

type PairRequest struct {
	// Address is the bridge's <host>:<port>, with or without the `tls:` of its endpoint.
	Address string

	// Fingerprint is the bridge's `sha256=` pin, as its dialog shows it.
	Fingerprint string

	PasswordFromStdin bool

	// NoStore writes the reader and verifies the password but keeps it nowhere.
	NoStore bool
}

type Pair struct {
	terminal    ports.Terminal
	credentials ports.CredentialStore
	probe       ports.PairingProbe
	readers     ports.ReaderConfigWriter
	shipped     ports.EndpointSource
}

// NewPair's shipped source is the readers this server knows without the user file, which pair never wrote.
func NewPair(terminal ports.Terminal, credentials ports.CredentialStore, probe ports.PairingProbe,
	readers ports.ReaderConfigWriter, shipped ports.EndpointSource) *Pair {
	return &Pair{terminal: terminal, credentials: credentials, probe: probe, readers: readers, shipped: shipped}
}

// Run writes nothing until the bridge has accepted the password.
func (p *Pair) Run(request PairRequest) error {
	endpoint, err := pairedEndpoint(request.Address, request.Fingerprint)
	if err != nil {
		return err
	}

	password, err := p.password(endpoint, request.PasswordFromStdin)
	if err != nil {
		return err
	}

	answer, err := p.probe.Authenticate(endpoint, password)
	if err != nil {
		return err
	}
	if answer.Busy {
		p.terminal.Say("The password was accepted. The bridge is busy with another session: " + answer.BusyMessage)
	} else {
		p.terminal.Say(fmt.Sprintf("The password was accepted by the %s bridge.", answer.Reader))
	}

	name, err := p.readerName(answer.Reader)
	if err != nil {
		return err
	}
	if err := p.mayReplace(name, endpoint); err != nil {
		return err
	}

	endpoint.Credential = name
	if err := p.readers.Put(entities.ConfiguredReader{Name: name, Endpoints: []entities.Endpoint{endpoint}}); err != nil {
		return err
	}
	p.terminal.Say(fmt.Sprintf("Wrote reader %q (%s) to %s.", name, endpoint, p.readers.Location()))

	if request.NoStore {
		p.terminal.Say(fmt.Sprintf("No password was stored. On the machine that runs the server, set %s "+
			"to the password.", p.credentials.EnvironmentVariable(name)))
	} else {
		if err := p.credentials.Store(name, password); err != nil {
			return fmt.Errorf("the reader was written but its password was not stored: %w", err)
		}
		p.terminal.Say(fmt.Sprintf("Stored the password as credential %q.", name))
	}
	p.terminal.Say(fmt.Sprintf("An agent connects with connect_reader(%q).", name))
	return nil
}

// pairedEndpoint returns a TLS endpoint whose Pin is set and whose Credential is not.
func pairedEndpoint(address, fingerprint string) (entities.Endpoint, error) {
	address = strings.TrimPrefix(strings.TrimSpace(address), string(entities.TransportTLS)+":")
	endpoint, err := entities.ParseEndpoint(string(entities.TransportTLS) + ":" + address)
	if err != nil {
		return entities.Endpoint{}, fmt.Errorf("bridge address: %w", err)
	}
	pin, err := entities.ParseKeyPin(strings.TrimSpace(fingerprint))
	if err != nil {
		return entities.Endpoint{}, fmt.Errorf("bridge fingerprint: %w", err)
	}
	endpoint.Pin = pin
	return endpoint, nil
}

// password checks the key before asking, so a wrong bridge is never told the password and the person learns why.
func (p *Pair) password(endpoint entities.Endpoint, fromStdin bool) (string, error) {
	var password string
	var err error
	if fromStdin {
		password, err = p.terminal.ReadSecretLine()
	} else {
		if err := p.probe.CheckKey(endpoint); err != nil {
			return "", err
		}
		p.terminal.Say(fmt.Sprintf("The bridge at %s presented the pinned key.", endpoint))
		password, err = p.terminal.AskSecret(fmt.Sprintf("Password for the bridge at %s: ", endpoint))
	}
	if err != nil {
		return "", err
	}
	if password == "" {
		return "", errors.New("no password was given; nothing was written")
	}
	return password, nil
}

func (p *Pair) readerName(offered string) (string, error) {
	prompt := "Reader name: "
	if offered != "" {
		prompt = fmt.Sprintf("Reader name [%s]: ", offered)
	}
	name, err := p.terminal.Ask(prompt, offered)
	if err != nil {
		return "", err
	}
	name = strings.TrimSpace(name)
	if name == "" {
		return "", errors.New("a reader name is needed; nothing was written")
	}
	if strings.IndexFunc(name, func(r rune) bool { return unicode.IsSpace(r) || unicode.IsControl(r) }) >= 0 {
		return "", fmt.Errorf("reader name %q: a name has no spaces or control characters", name)
	}
	return name, nil
}

// mayReplace asks before replacing a reader pair did not write: a shipped one, or one written by hand.
func (p *Pair) mayReplace(name string, endpoint entities.Endpoint) error {
	existing, found, err := p.readers.Reader(name)
	if err != nil {
		return err
	}
	if found && writtenByPair(existing) {
		return nil
	}
	if !found {
		shipped, ok := p.shippedReader(name)
		if !ok {
			return nil
		}
		existing = shipped
	}
	agreed, err := p.terminal.Confirm(fmt.Sprintf("A reader named %q already exists (%s) and pair did not "+
		"write it. Replace it with %s?", name, describe(existing), endpoint))
	if err != nil {
		return err
	}
	if !agreed {
		return fmt.Errorf("reader %q was kept; nothing was written. Run pair again and choose another name", name)
	}
	return nil
}

func (p *Pair) shippedReader(name string) (entities.ConfiguredReader, bool) {
	for _, reader := range p.shipped.Readers() {
		if reader.Name == name {
			return reader, true
		}
	}
	return entities.ConfiguredReader{}, false
}

// writtenByPair is the one shape pair writes: a single TLS endpoint whose credential is the reader's own name.
func writtenByPair(reader entities.ConfiguredReader) bool {
	return len(reader.Endpoints) == 1 && reader.Endpoints[0].Kind == entities.TransportTLS &&
		reader.Endpoints[0].Credential == reader.Name
}

func describe(reader entities.ConfiguredReader) string {
	spelled := make([]string, 0, len(reader.Endpoints))
	for _, endpoint := range reader.Endpoints {
		spelled = append(spelled, endpoint.String())
	}
	return strings.Join(spelled, ", ")
}
