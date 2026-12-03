// screenreader-mcp domain -- the Terminal port.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the person at the terminal running `pair` or `unpair`.
// IMPLEMENTED BY: adapters/terminal/console.go, and fakes/terminal.go.
// USED BY: the pair and unpair controllers.
package ports

type Terminal interface {
	Say(text string)

	// Ask returns fallback when the person enters nothing or standard input has ended.
	Ask(prompt, fallback string) (string, error)

	// AskSecret reads without echo, and fails when there is no terminal to read from.
	AskSecret(prompt string) (string, error)

	// ReadSecretLine reads one line of standard input without prompting, for a provisioning script.
	ReadSecretLine() (string, error)

	// Confirm is false when standard input has ended, so an unattended run never agrees by default.
	Confirm(question string) (bool, error)
}
