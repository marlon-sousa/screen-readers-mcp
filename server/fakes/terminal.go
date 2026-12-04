// screenreader-mcp fakes -- FakeTerminal: the Terminal port double.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: test double for domain/ports/terminal.go.
// USED BY: the pair and unpair controller tests.
//
// Unscripted answers behave as ended standard input: Ask gives its fallback and Confirm says no.
package fakes

import (
	"errors"
	"sync"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

type FakeTerminal struct {
	mu         sync.Mutex
	answers    []string
	secrets    []string
	stdinLines []string
	confirms   []bool
	noTerminal bool
	said       []string
	prompts    []string
}

var _ ports.Terminal = (*FakeTerminal)(nil)

func NewFakeTerminal() *FakeTerminal { return &FakeTerminal{} }

func (f *FakeTerminal) WillAnswer(answers ...string) {
	f.lock(func() { f.answers = append(f.answers, answers...) })
}

func (f *FakeTerminal) WillTypeSecret(secret string) {
	f.lock(func() { f.secrets = append(f.secrets, secret) })
}

func (f *FakeTerminal) WillPipe(line string) {
	f.lock(func() { f.stdinLines = append(f.stdinLines, line) })
}

func (f *FakeTerminal) WillConfirm(agreed bool) {
	f.lock(func() { f.confirms = append(f.confirms, agreed) })
}

// HasNoTerminal makes AskSecret fail, as it does when standard input is not a console.
func (f *FakeTerminal) HasNoTerminal() { f.lock(func() { f.noTerminal = true }) }

func (f *FakeTerminal) Said() []string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return append([]string(nil), f.said...)
}

func (f *FakeTerminal) Prompts() []string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return append([]string(nil), f.prompts...)
}

func (f *FakeTerminal) Say(text string) { f.lock(func() { f.said = append(f.said, text) }) }

func (f *FakeTerminal) Ask(prompt, fallback string) (string, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.prompts = append(f.prompts, prompt)
	if len(f.answers) == 0 {
		return fallback, nil
	}
	answer := f.answers[0]
	f.answers = f.answers[1:]
	if answer == "" {
		return fallback, nil
	}
	return answer, nil
}

func (f *FakeTerminal) AskSecret(prompt string) (string, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.prompts = append(f.prompts, prompt)
	if f.noTerminal {
		return "", errors.New("fake: no terminal to read a password from")
	}
	if len(f.secrets) == 0 {
		return "", errNothingScripted
	}
	secret := f.secrets[0]
	f.secrets = f.secrets[1:]
	return secret, nil
}

func (f *FakeTerminal) ReadSecretLine() (string, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if len(f.stdinLines) == 0 {
		return "", nil
	}
	line := f.stdinLines[0]
	f.stdinLines = f.stdinLines[1:]
	return line, nil
}

func (f *FakeTerminal) Confirm(question string) (bool, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.prompts = append(f.prompts, question)
	if len(f.confirms) == 0 {
		return false, nil
	}
	agreed := f.confirms[0]
	f.confirms = f.confirms[1:]
	return agreed, nil
}

func (f *FakeTerminal) lock(do func()) {
	f.mu.Lock()
	defer f.mu.Unlock()
	do()
}
