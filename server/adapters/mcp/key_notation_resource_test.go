// screenreader-mcp adapters -- the screenreader://key-notation resource's tests.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package mcp_test

import (
	"context"
	"strings"
	"testing"

	sdk "github.com/modelcontextprotocol/go-sdk/mcp"

	mcpadapter "github.com/marlon-sousa/screen-readers-mcp/server/adapters/mcp"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

func (h *harness) keyNotation(t *testing.T) string {
	t.Helper()
	read, err := h.session.ReadResource(context.Background(), &sdk.ReadResourceParams{URI: mcpadapter.KeyNotationURI})
	if err != nil {
		t.Fatalf("reading %s: %v", mcpadapter.KeyNotationURI, err)
	}
	if len(read.Contents) != 1 {
		t.Fatalf("contents = %d, want one document", len(read.Contents))
	}
	return read.Contents[0].Text
}

func connectedOn(h *harness, platform string) {
	h.control.SetConnection(&ports.ReaderConnection{Session: entities.ReaderSession{
		Machine: entities.Machine{Platform: platform},
	}})
}

func TestWithNothingConnectedEveryPlatformsTableIsServed(t *testing.T) {
	document := newHarness(t).keyNotation(t)

	for _, heading := range []string{"## macos", "## windows"} {
		if !strings.Contains(document, heading) {
			t.Errorf("no %q table in:\n%s", heading, document)
		}
	}
}

func TestOnlyTheConnectedPlatformsTableIsServed(t *testing.T) {
	h := newHarness(t)
	connectedOn(h, "macos")

	document := h.keyNotation(t)

	if !strings.Contains(document, "## macos") || strings.Contains(document, "## windows") {
		t.Errorf("want the macos table alone, got:\n%s", document)
	}
	if !strings.Contains(document, "| `forwardDelete` |") {
		t.Errorf("the macos key forwardDelete is not listed:\n%s", document)
	}
	if !strings.Contains(document, "| `backspace` | `delete` |") {
		t.Errorf("backspace is not shown refused in favour of delete:\n%s", document)
	}
}

func TestAPlatformWithNoTableIsNamedAndEveryTableServed(t *testing.T) {
	h := newHarness(t)
	connectedOn(h, "android")

	document := h.keyNotation(t)

	if !strings.Contains(document, "`android`, which has no table here") {
		t.Errorf("the unknown platform is not named:\n%s", document)
	}
	if !strings.Contains(document, "## macos") || !strings.Contains(document, "## windows") {
		t.Errorf("want every table, got:\n%s", document)
	}
}

func TestEachNameIsListedOnceWithItsOtherSpellings(t *testing.T) {
	h := newHarness(t)
	connectedOn(h, "windows")

	document := h.keyNotation(t)

	if !strings.Contains(document, "| `control` | `ctrl` |") {
		t.Errorf("ctrl is not shown as another spelling of control:\n%s", document)
	}
	if strings.Count(document, "| `control` |") != 1 {
		t.Errorf("control is listed more than once:\n%s", document)
	}
}

func TestTheReaderKeyAndEachReadersOwnNameForItAreStated(t *testing.T) {
	document := newHarness(t).keyNotation(t)

	for _, want := range []string{"`sr+f7`", "`nvda` on nvda", "`vo` on voiceover"} {
		if !strings.Contains(document, want) {
			t.Errorf("%q missing from:\n%s", want, document)
		}
	}
}

func TestFunctionKeysAreListedInNumericOrder(t *testing.T) {
	h := newHarness(t)
	connectedOn(h, "windows")

	document := h.keyNotation(t)

	f2, f10 := strings.Index(document, "| `f2` |"), strings.Index(document, "| `f10` |")
	if f2 < 0 || f10 < 0 || f2 > f10 {
		t.Errorf("f2 at %d, f10 at %d: want f2 first\n%s", f2, f10, document)
	}
}

func TestNoParagraphIsFollowedByTwoBlankLines(t *testing.T) {
	for _, platform := range []string{"", "windows", "android"} {
		h := newHarness(t)
		if platform != "" {
			connectedOn(h, platform)
		}

		if document := h.keyNotation(t); strings.Contains(document, "\n\n\n") {
			t.Errorf("platform %q: two blank lines in a row:\n%s", platform, document)
		}
	}
}

func TestARefusedNameIsWrittenAsTheOtherPlatformWritesIt(t *testing.T) {
	h := newHarness(t)
	connectedOn(h, "windows")

	document := h.keyNotation(t)

	if !strings.Contains(document, "| `forwardDelete` | `delete` |") {
		t.Errorf("forwardDelete is not shown as macOS writes it:\n%s", document)
	}
}
