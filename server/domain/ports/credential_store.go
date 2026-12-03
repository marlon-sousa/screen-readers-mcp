// screenreader-mcp domain -- the CredentialStore port.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the passwords a server proves to bridges on other machines, kept by credential name.
// IMPLEMENTED BY: adapters/credentials/store.go, and fakes/credential_store.go.
// USED BY: adapters/bridge/authenticator.go, and the pair and unpair controllers.
//
// A secret it returns is used for one connection and never kept, logged or put in an error.
package ports

type CredentialStore interface {
	// Lookup's error names the credential and how a person supplies it, never the secret.
	Lookup(name string) (string, error)

	Store(name, secret string) error

	// Delete of a credential that is not stored succeeds.
	Delete(name string) error

	// EnvironmentVariable is the variable that supplies this credential instead of the store.
	EnvironmentVariable(name string) string
}
