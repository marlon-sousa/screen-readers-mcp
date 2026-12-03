// screenreader-mcp adapters -- Store: the CredentialStore.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter implementing the CredentialStore port: the environment first, then the credentials file.
// BUILT BY: wiring/wiring.go and cmd/screenreader-mcp/pair.go.
// USED BY: adapters/bridge/authenticator.go, and the pair and unpair controllers.
package credentials

import (
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"strings"

	credentialports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/credentials/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

const variablePrefix = "SCREENREADER_MCP_CREDENTIAL_"

// LookupEnv has os.LookupEnv's shape.
type LookupEnv func(key string) (string, bool)

type Store struct {
	lookupEnv LookupEnv
	// file nil means this host has no configuration directory, so only the environment can supply a credential.
	file credentialports.SecretFile
}

var _ ports.CredentialStore = (*Store)(nil)

func NewStore(lookupEnv LookupEnv, file credentialports.SecretFile) *Store {
	return &Store{lookupEnv: lookupEnv, file: file}
}

// MissingCredentialError names the credential and its remedies; there is no secret in it to leak.
type MissingCredentialError struct {
	Name     string
	Variable string
	File     string
}

func (e *MissingCredentialError) Error() string {
	where := ""
	if e.File != "" {
		where = " in " + e.File
	}
	return fmt.Sprintf("no password for credential %q: set the environment variable %s, or run "+
		"`screenreader-mcp pair` to store one%s", e.Name, e.Variable, where)
}

// ExposedFileError refuses a credentials file others can read, as SSH refuses such a private key.
type ExposedFileError struct {
	File string
}

func (e *ExposedFileError) Error() string {
	return fmt.Sprintf("%s can be read or changed by other users, so its passwords are not used; "+
		"restrict it with: chmod 600 '%s'", e.File, e.File)
}

// EnvironmentVariable upper-cases the name and turns every character outside A-Z and 0-9 into an underscore.
func (s *Store) EnvironmentVariable(name string) string {
	var variable strings.Builder
	variable.WriteString(variablePrefix)
	for _, r := range strings.ToUpper(name) {
		if (r >= 'A' && r <= 'Z') || (r >= '0' && r <= '9') {
			variable.WriteRune(r)
		} else {
			variable.WriteByte('_')
		}
	}
	return variable.String()
}

// Lookup treats a variable set to the empty string as unset, since no bridge accepts an empty password.
func (s *Store) Lookup(name string) (string, error) {
	if secret, ok := s.lookupEnv(s.EnvironmentVariable(name)); ok && secret != "" {
		return secret, nil
	}
	secrets, err := s.read()
	if err != nil {
		return "", err
	}
	if secret, ok := secrets[name]; ok && secret != "" {
		return secret, nil
	}
	return "", s.missing(name)
}

func (s *Store) Store(name, secret string) error {
	if s.file == nil {
		return errors.New("this machine has no user configuration directory to keep a credentials file in")
	}
	if name == "" || secret == "" {
		return errors.New("a credential needs a name and a password")
	}
	secrets, err := s.read()
	if err != nil {
		return err
	}
	secrets[name] = secret
	return s.write(secrets)
}

func (s *Store) Delete(name string) error {
	if s.file == nil {
		return nil
	}
	secrets, err := s.read()
	if err != nil {
		return err
	}
	if _, ok := secrets[name]; !ok {
		return nil
	}
	delete(secrets, name)
	return s.write(secrets)
}

func (s *Store) missing(name string) error {
	missing := &MissingCredentialError{Name: name, Variable: s.EnvironmentVariable(name)}
	if s.file != nil {
		missing.File = s.file.Path()
	}
	return missing
}

// read returns an empty map when there is no file, and refuses one that others can read before reading it.
func (s *Store) read() (map[string]string, error) {
	secrets := map[string]string{}
	if s.file == nil {
		return secrets, nil
	}
	exposed, err := s.file.ReadableByOthers()
	if err != nil {
		return nil, fmt.Errorf("checking %s: %w", s.file.Path(), err)
	}
	if exposed {
		return nil, &ExposedFileError{File: s.file.Path()}
	}
	raw, err := s.file.Read()
	if errors.Is(err, fs.ErrNotExist) {
		return secrets, nil
	}
	if err != nil {
		return nil, fmt.Errorf("reading %s: %w", s.file.Path(), err)
	}
	if err := json.Unmarshal(raw, &secrets); err != nil {
		// The decoder's message can quote the file's content, which is a password.
		return nil, fmt.Errorf("%s is not a JSON object mapping credential names to passwords", s.file.Path())
	}
	if secrets == nil {
		secrets = map[string]string{}
	}
	return secrets, nil
}

func (s *Store) write(secrets map[string]string) error {
	encoded, err := json.MarshalIndent(secrets, "", "\t")
	if err != nil {
		return err
	}
	if err := s.file.Write(append(encoded, '\n')); err != nil {
		return fmt.Errorf("writing %s: %w", s.file.Path(), err)
	}
	return nil
}
