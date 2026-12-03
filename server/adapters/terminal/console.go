// screenreader-mcp adapters -- Console: the Terminal leaf.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: leaf adapter implementing the Terminal port over standard input and output, reading a password without echo.
// BUILT BY: cmd/screenreader-mcp/pair.go.
// USED BY: the pair and unpair controllers.
package terminal

import (
	"bufio"
	"errors"
	"fmt"
	"io"
	"os"
	"strings"

	"golang.org/x/term"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

type Console struct {
	in  *bufio.Reader
	fd  int
	out io.Writer
}

var _ ports.Terminal = (*Console)(nil)

func NewConsole() *Console {
	return &Console{in: bufio.NewReader(os.Stdin), fd: int(os.Stdin.Fd()), out: os.Stdout}
}

func (c *Console) Say(text string) { fmt.Fprintln(c.out, text) }

func (c *Console) Ask(prompt, fallback string) (string, error) {
	fmt.Fprint(c.out, prompt)
	line, err := c.readLine()
	if err != nil {
		return "", err
	}
	if line = strings.TrimSpace(line); line == "" {
		return fallback, nil
	}
	return line, nil
}

func (c *Console) AskSecret(prompt string) (string, error) {
	if !term.IsTerminal(c.fd) {
		return "", errors.New("standard input is not a terminal, so the password cannot be read without echo; " +
			"pipe it in and pass --password-stdin")
	}
	fmt.Fprint(c.out, prompt)
	secret, err := term.ReadPassword(c.fd)
	fmt.Fprintln(c.out)
	if err != nil {
		return "", fmt.Errorf("reading the password: %w", err)
	}
	return string(secret), nil
}

func (c *Console) ReadSecretLine() (string, error) { return c.readLine() }

func (c *Console) Confirm(question string) (bool, error) {
	fmt.Fprint(c.out, question+" [y/N] ")
	line, err := c.readLine()
	if err != nil {
		return false, err
	}
	answer := strings.ToLower(strings.TrimSpace(line))
	return answer == "y" || answer == "yes", nil
}

// readLine returns what was read before the end of input as a line, and the empty string after it.
func (c *Console) readLine() (string, error) {
	line, err := c.in.ReadString('\n')
	if err != nil && !errors.Is(err, io.EOF) {
		return "", err
	}
	return strings.TrimRight(line, "\r\n"), nil
}
