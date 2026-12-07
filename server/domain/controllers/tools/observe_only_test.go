// screenreader-mcp domain -- tests for the observe-only refusal in ToolContext.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package tools

import (
	"errors"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

func observeContext(listed ...string) ToolContext {
	return ToolContext{
		Tool: "press_gesture",
		Connection: &ports.ReaderConnection{Session: entities.ReaderSession{
			Reader:   entities.ReaderIdentity{Name: "nvda"},
			Control:  entities.ControlObserve,
			Features: entities.NewSet(listed),
		}},
	}
}

func TestAWithheldPortInAnObserveSessionSaysObserveNotFeatureNotOffered(t *testing.T) {
	_, err := observeContext(string(entities.FeatureInputKeys)).Gestures()

	var failure *FeatureError
	if !errors.As(err, &failure) {
		t.Fatalf("Gestures() error = %v, want a FeatureError", err)
	}
	if failure.FailureCode() != FailureObserveOnly {
		t.Errorf("code = %q, want %q", failure.FailureCode(), FailureObserveOnly)
	}
	if !strings.Contains(err.Error(), "control observe") {
		t.Errorf("message %q does not name the control mode", err.Error())
	}
}

func TestAFeatureTheReaderNeverListedStillSaysFeatureNotOfferedInObserve(t *testing.T) {
	_, err := observeContext().Gestures()

	var failure *FeatureError
	if !errors.As(err, &failure) || failure.FailureCode() != FailureFeatureNotOffered {
		t.Fatalf("Gestures() error = %v, want featureNotOffered", err)
	}
}
