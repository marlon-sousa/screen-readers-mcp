// screenreader-mcp testsupport -- builders for a live ReaderConnection.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: test scaffolding, not a port double.
// USED BY: the connection and tool controllers' tests, which need a session with given features and no bridge.
package testsupport

import (
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
)

// Feature ports are set only for the features named and left nil otherwise, as the real handshake does.
type Connection struct {
	Connection *ports.ReaderConnection

	// Each fake is nil unless one of its features was listed; a fake behind two ports is shared by both.
	Lifecycle  *fakes.FakeSessionLifecycle
	Speech     *fakes.FakeSpeechReader
	Braille    *fakes.FakeBrailleReader
	Gestures   *fakes.FakeGestureSender
	Focus      *fakes.FakeFocusInspector
	State      *fakes.FakeStateInspector
	StateWrite *fakes.FakeStateWriter
	Config     *fakes.FakeConfig
	Interact   *fakes.FakeInteraction
	Text       *fakes.FakeTextTyper
	LogReader  *fakes.FakeLogReader
	Guidance   *fakes.FakeGuidanceReader
	Listener   *fakes.FakeUserListener
}

func NewConnection(reader string, listed ...entities.Feature) *Connection {
	names := make([]string, len(listed))
	for i, feature := range listed {
		names[i] = string(feature)
	}
	set := entities.NewSet(names)

	built := &Connection{Lifecycle: fakes.NewFakeSessionLifecycle()}
	built.Connection = &ports.ReaderConnection{
		Session: entities.ReaderSession{
			Reader: entities.ReaderIdentity{Name: reader, Version: "1.0"},
			Machine: entities.Machine{
				Platform: "windows", PlatformVersion: "Windows 11 24H2", Language: "en_US", KeyboardLayout: "US",
			},
			Features:        set,
			Mode:            entities.CaptureSilent,
			Synth:           "fakesynth",
			LogPath:         `C:\logs\session.log`,
			ProtocolVersion: 1,
		},
		Endpoint:  entities.Endpoint{Kind: entities.TransportLocal, Address: reader + "McpBridge"},
		Lifecycle: built.Lifecycle,
	}

	if set.Has(entities.FeatureQuerySpeech) {
		built.Speech = fakes.NewFakeSpeechReader()
		built.Connection.Speech = built.Speech
	}
	if set.Has(entities.FeatureQueryBraille) {
		built.Braille = fakes.NewFakeBrailleReader()
		built.Connection.Braille = built.Braille
	}
	if set.Has(entities.FeatureInputKeys) {
		built.Gestures = fakes.NewFakeGestureSender()
		built.Connection.Gestures = built.Gestures
	}
	if set.Has(entities.FeatureQueryFocus) {
		built.Focus = fakes.NewFakeFocusInspector()
		built.Connection.Focus = built.Focus
	}
	if set.Has(entities.FeatureQueryState) {
		built.State = fakes.NewFakeStateInspector()
		built.Connection.State = built.State
	}
	if set.Has(entities.FeatureControlState) {
		built.StateWrite = fakes.NewFakeStateWriter()
		built.Connection.StateWrite = built.StateWrite
	}
	if set.Has(entities.FeatureQueryConfig) || set.Has(entities.FeatureControlConfig) {
		built.Config = fakes.NewFakeConfig()
	}
	if set.Has(entities.FeatureQueryConfig) {
		built.Connection.ConfigRead = built.Config
	}
	if set.Has(entities.FeatureControlConfig) {
		built.Connection.ConfigWrite = built.Config
	}
	if set.Has(entities.FeatureInteractAnnounce) || set.Has(entities.FeatureInteractAsk) {
		built.Interact = fakes.NewFakeInteraction()
	}
	if set.Has(entities.FeatureInteractAnnounce) {
		built.Connection.Announcer = built.Interact
	}
	if set.Has(entities.FeatureInteractAsk) {
		built.Connection.Asker = built.Interact
	}
	if set.Has(entities.FeatureInputText) {
		built.Text = fakes.NewFakeTextTyper()
		built.Connection.Text = built.Text
	}
	if set.Has(entities.FeatureQueryLog) || set.Has(entities.FeatureControlLogLevel) {
		built.LogReader = fakes.NewFakeLogReader()
	}
	if set.Has(entities.FeatureQueryLog) {
		built.Connection.ReaderLog = built.LogReader
	}
	if set.Has(entities.FeatureControlLogLevel) {
		built.Connection.LogLevel = built.LogReader
	}
	if set.Has(entities.FeatureQueryGuidance) {
		built.Guidance = fakes.NewFakeGuidanceReader()
		built.Connection.Guidance = built.Guidance
	}
	if set.Has(entities.FeatureInteractListen) {
		built.Listener = fakes.NewFakeUserListener()
		built.Connection.Listener = built.Listener
	}
	return built
}

func EveryFeature() []entities.Feature {
	return entities.AllFeatures()
}
