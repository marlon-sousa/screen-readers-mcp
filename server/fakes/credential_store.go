// screenreader-mcp fakes -- FakeCredentialStore: the CredentialStore port double.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: test double for domain/ports/credential_store.go.
// USED BY: the pair and unpair controller tests, and the authenticator tests.
package fakes

import (
	"fmt"
	"strings"
	"sync"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

type FakeCredentialStore struct {
	mu       sync.Mutex
	secrets  map[string]string
	storeErr error
	deleted  []string
	lookups  int
}

var _ ports.CredentialStore = (*FakeCredentialStore)(nil)

func NewFakeCredentialStore() *FakeCredentialStore {
	return &FakeCredentialStore{secrets: map[string]string{}}
}

func (f *FakeCredentialStore) FailStores(err error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.storeErr = err
}

func (f *FakeCredentialStore) Secret(name string) (string, bool) {
	f.mu.Lock()
	defer f.mu.Unlock()
	secret, ok := f.secrets[name]
	return secret, ok
}

func (f *FakeCredentialStore) Deleted() []string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return append([]string(nil), f.deleted...)
}

func (f *FakeCredentialStore) Lookups() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.lookups
}

func (f *FakeCredentialStore) Lookup(name string) (string, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.lookups++
	secret, ok := f.secrets[name]
	if !ok {
		return "", fmt.Errorf("fake: no credential %q", name)
	}
	return secret, nil
}

func (f *FakeCredentialStore) Store(name, secret string) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.storeErr != nil {
		return f.storeErr
	}
	f.secrets[name] = secret
	return nil
}

func (f *FakeCredentialStore) Delete(name string) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	delete(f.secrets, name)
	f.deleted = append(f.deleted, name)
	return nil
}

func (f *FakeCredentialStore) EnvironmentVariable(name string) string {
	return "FAKE_CREDENTIAL_" + strings.ToUpper(name)
}
