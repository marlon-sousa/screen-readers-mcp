//go:build conformance

// screenreader-mcp tests -- an observe-only session against the REAL Python bridge.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: conformance scenario: the built server binary opens an observe-only session over a real transport and
// the real bridge confirms it, so a dropped echo or a bridge that stops refusing fails here.
package conformance_test

import (
	"strings"
	"testing"
)

func TestAnObserveSessionIsConfirmedByTheRealBridgeAndCannotMoveTheMachine(t *testing.T) {
	bridge := startPythonBridge(t, "tls")
	harness := startServer(t, bridge)

	result := harness.ConnectObserving(t)
	if result.IsError {
		t.Fatalf("connect_reader control observe failed: %s\nthe bridge said:\n%s", result.Text, bridge.Stderr())
	}
	var session struct {
		Control string `json:"control"`
	}
	result.Decode(t, &session)
	if session.Control != "observe" {
		t.Errorf("control = %q, want the bridge's echo of observe", session.Control)
	}

	for _, tool := range []string{"press_gesture", "type_text"} {
		arguments := map[string]any{"gestures": []string{scriptedKey}}
		if tool == "type_text" {
			arguments = map[string]any{"text": typedText}
		}
		refusal := harness.Call(t, tool, arguments)
		if !refusal.IsError {
			t.Errorf("%s succeeded in an observe session: %s", tool, refusal.Text)
		}
		if !strings.Contains(refusal.Text, "observeOnly") && !strings.Contains(refusal.Text, "control observe") {
			t.Errorf("%s was refused without naming the control mode: %s", tool, refusal.Text)
		}
	}

	var speech struct {
		Entries []any `json:"entries"`
	}
	if read := harness.Call(t, "get_speech", map[string]any{"since_index": 0}); read.IsError {
		t.Errorf("get_speech failed in an observe session: %s", read.Text)
	} else {
		read.Decode(t, &speech)
	}

	disconnect(t, harness)
}
