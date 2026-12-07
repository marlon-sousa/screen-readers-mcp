// screenreader-mcp domain -- tests for control_mode.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package entities_test

import (
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

func TestParseControlMode(t *testing.T) {
	cases := map[string]entities.ControlMode{
		"":        entities.ControlFull,
		"full":    entities.ControlFull,
		"observe": entities.ControlObserve,
	}
	for input, want := range cases {
		got, err := entities.ParseControlMode(input)
		if err != nil || got != want {
			t.Errorf("ParseControlMode(%q) = %q, %v; want %q", input, got, err, want)
		}
	}
}

func TestParseControlModeRejectsAnUnknownValueRatherThanReadingItAsFull(t *testing.T) {
	if _, err := entities.ParseControlMode("lenient"); err == nil {
		t.Fatal("an unknown control mode was accepted")
	}
}
