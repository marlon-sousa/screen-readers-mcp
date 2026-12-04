// screenreader-mcp domain -- ToolContext's tests.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package tools_test

import (
	"errors"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers/tools"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

func context(t *testing.T, announced ...entities.Feature) tools.ToolContext {
	t.Helper()
	built := testsupport.NewConnection("nvda", announced...)
	return tools.ToolContext{Tool: "get_braille", Connection: built.Connection}
}

func TestAnAnnouncedFeatureYieldsItsPort(t *testing.T) {
	ctx := context(t, entities.FeatureQueryBraille)

	braille, err := ctx.Braille()
	if err != nil {
		t.Fatalf("Braille() = %v, want the port the reader announced", err)
	}
	if braille == nil {
		t.Error("Braille() returned a nil port with no error")
	}
}

func TestAnUnlistedFeatureIsAStructuredError(t *testing.T) {
	ctx := context(t, entities.FeatureQuerySpeech)

	_, err := ctx.Braille()

	var feature *tools.FeatureError
	if !errors.As(err, &feature) {
		t.Fatalf("Braille() = %v, want a *FeatureError", err)
	}
	if feature.Feature != entities.FeatureQueryBraille {
		t.Errorf("Feature = %q, want query.braille", feature.Feature)
	}
	if feature.Reader != "nvda" {
		t.Errorf("Reader = %q, want the connected reader named", feature.Reader)
	}
	if feature.Tool != "get_braille" {
		t.Errorf("Tool = %q, want the tool that failed named", feature.Tool)
	}
	if !strings.Contains(err.Error(), "does not offer") {
		t.Errorf("message = %q, want it to say the reader does not offer it", err)
	}
}

func TestNoSessionAtAllSaysToConnectFirst(t *testing.T) {
	ctx := tools.ToolContext{Tool: "get_braille"}

	_, err := ctx.Braille()

	var feature *tools.FeatureError
	if !errors.As(err, &feature) {
		t.Fatalf("Braille() = %v, want a *FeatureError", err)
	}
	if feature.Reader != "" {
		t.Errorf("Reader = %q, want empty when nothing is connected", feature.Reader)
	}
	if !strings.Contains(err.Error(), "connect_reader") {
		t.Errorf("message = %q, want it to name the tool that fixes this", err)
	}
}

// A table, because the failure guarded against is one accessor added later that returns its field directly.
func TestEveryFeatureAccessorGates(t *testing.T) {
	ctx := context(t) // a reader announcing nothing at all

	accessors := []struct {
		feature entities.Feature
		get     func() (any, error)
	}{
		{entities.FeatureQuerySpeech, func() (any, error) { return ctx.Speech() }},
		{entities.FeatureQueryBraille, func() (any, error) { return ctx.Braille() }},
		{entities.FeatureInputKeys, func() (any, error) { return ctx.Gestures() }},
		{entities.FeatureQueryFocus, func() (any, error) { return ctx.Focus() }},
		{entities.FeatureInputText, func() (any, error) { return ctx.Text() }},
		{entities.FeatureQueryState, func() (any, error) { return ctx.State() }},
		{entities.FeatureControlState, func() (any, error) { return ctx.StateWriter() }},
		{entities.FeatureQueryConfig, func() (any, error) { return ctx.ConfigInspector() }},
		{entities.FeatureControlConfig, func() (any, error) { return ctx.ConfigSetter() }},
		{entities.FeatureInteractAnnounce, func() (any, error) { return ctx.Announcer() }},
		{entities.FeatureInteractAsk, func() (any, error) { return ctx.Asker() }},
		{entities.FeatureInteractListen, func() (any, error) { return ctx.Listener() }},
		{entities.FeatureQueryLog, func() (any, error) { return ctx.ReaderLog() }},
		{entities.FeatureControlLogLevel, func() (any, error) { return ctx.LogLevelSetter() }},
		{entities.FeatureQueryPage, func() (any, error) { return ctx.Document() }},
	}

	for _, accessor := range accessors {
		t.Run(string(accessor.feature), func(t *testing.T) {
			_, err := accessor.get()

			var feature *tools.FeatureError
			if !errors.As(err, &feature) {
				t.Fatalf("= %v, want a *FeatureError", err)
			}
			if feature.Feature != accessor.feature {
				t.Errorf("Feature = %q, want %q", feature.Feature, accessor.feature)
			}
		})
	}
}

func TestAReaderAnnouncingEverythingYieldsEveryPort(t *testing.T) {
	ctx := context(t, testsupport.EveryFeature()...)

	if _, err := ctx.Speech(); err != nil {
		t.Errorf("Speech: %v", err)
	}
	if _, err := ctx.Braille(); err != nil {
		t.Errorf("Braille: %v", err)
	}
	if _, err := ctx.Gestures(); err != nil {
		t.Errorf("Gestures: %v", err)
	}
	if _, err := ctx.Focus(); err != nil {
		t.Errorf("Focus: %v", err)
	}
	if _, err := ctx.State(); err != nil {
		t.Errorf("State: %v", err)
	}
	if _, err := ctx.ConfigInspector(); err != nil {
		t.Errorf("ConfigInspector: %v", err)
	}
	if _, err := ctx.ConfigSetter(); err != nil {
		t.Errorf("ConfigSetter: %v", err)
	}
	if _, err := ctx.Announcer(); err != nil {
		t.Errorf("Announcer: %v", err)
	}
	if _, err := ctx.Asker(); err != nil {
		t.Errorf("Asker: %v", err)
	}
	if _, err := ctx.LogLevelSetter(); err != nil {
		t.Errorf("LogLevelSetter: %v", err)
	}
	if _, err := ctx.Listener(); err != nil {
		t.Errorf("Listener: %v", err)
	}
}

func TestSessionIsTheEstablishedSessionOrAnError(t *testing.T) {
	ctx := context(t, entities.FeatureQuerySpeech)

	session, err := ctx.Session()
	if err != nil {
		t.Fatalf("Session() = %v, want the live session", err)
	}
	if session.Reader.Name != "nvda" {
		t.Errorf("reader = %q, want nvda", session.Reader.Name)
	}

	empty := tools.ToolContext{Tool: "status"}
	if _, err := empty.Session(); err == nil {
		t.Error("Session() with no connection returned no error")
	}
}
