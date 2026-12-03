// screenreader-mcp domain -- Unpair: forgetting a bridge and its password together.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: controller for the `unpair` use case: remove a reader from the user file and every credential it names.
// BUILT BY: cmd/screenreader-mcp/pair.go.
// USED BY: the `unpair` subcommand, run by a person in a terminal and never by an MCP tool.
package controllers

import (
	"fmt"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

type Unpair struct {
	terminal    ports.Terminal
	credentials ports.CredentialStore
	readers     ports.ReaderConfigWriter
}

func NewUnpair(terminal ports.Terminal, credentials ports.CredentialStore, readers ports.ReaderConfigWriter) *Unpair {
	return &Unpair{terminal: terminal, credentials: credentials, readers: readers}
}

// Run deletes the credentials before the reader, so a failure part way can leave a reader without a password but
// never a password without a reader.
func (u *Unpair) Run(name string) error {
	reader, found, err := u.readers.Reader(name)
	if err != nil {
		return err
	}
	if !found {
		return fmt.Errorf("%s holds no reader named %q; nothing was removed", u.readers.Location(), name)
	}
	for _, endpoint := range reader.Endpoints {
		if endpoint.Credential == "" {
			continue
		}
		if err := u.credentials.Delete(endpoint.Credential); err != nil {
			return fmt.Errorf("the password of credential %q was not removed, so reader %q was kept: %w",
				endpoint.Credential, name, err)
		}
		u.terminal.Say(fmt.Sprintf("Removed the stored password of credential %q. A password supplied by %s "+
			"is not touched; unset it where it is set.", endpoint.Credential,
			u.credentials.EnvironmentVariable(endpoint.Credential)))
	}
	if _, err := u.readers.Remove(name); err != nil {
		return err
	}
	u.terminal.Say(fmt.Sprintf("Removed reader %q from %s.", name, u.readers.Location()))
	return nil
}
