// screenreader-mcp domain -- ToolContext and ConnectionControl.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: parameter object (ToolContext) plus the narrow interface to the connection lifecycle (ConnectionControl); it does no IO.
// BUILT BY: dispatcher.go, freshly per call.
// USED BY: every tool in this directory.
package tools

import (
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

// ConnectionControl is satisfied by domain/controllers/connection.go.
type ConnectionControl interface {
	// List learns what it can about each endpoint without dialing anything.
	List() entities.ReaderListing

	// Connect tries the named reader's endpoints in declared order, never retrying or falling back to another reader.
	Connect(readerName string, opts ports.SessionOptions) (*ports.ReaderConnection, error)

	Disconnect() error

	Status() entities.ConnectionStatus

	// Current is the live connection, or nil when there is none.
	Current() *ports.ReaderConnection

	// Verify pings and records any loss it finds; it also returns nil when there is no session to verify.
	Verify() (ports.PingReport, error)
}

// UpdateSource is satisfied by domain/controllers/update_check.go.
type UpdateSource interface {
	// Updates is empty until the check has answered, and when everything is current.
	Updates(reader, bridgeVersion string) []entities.Update
}

// Feature ports are reachable only through the accessor methods, so a gated tool cannot skip the feature check.
type ToolContext struct {
	Tool string

	Control ConnectionControl

	// Connection is nil when no session is live.
	Connection *ports.ReaderConnection

	Clock ports.Clock
	Log   ports.Log

	// Updates is nil when the update check is turned off.
	Updates UpdateSource

	// Done closes when the agent abandons the call; nil never closes.
	Done <-chan struct{}
}

func (c ToolContext) UpdatesFor(reader, bridgeVersion string) []entities.Update {
	if c.Updates == nil {
		return nil
	}
	return c.Updates.Updates(reader, bridgeVersion)
}

func (c ToolContext) Session() (entities.ReaderSession, error) {
	if c.Connection == nil {
		return entities.ReaderSession{}, c.missing("")
	}
	return c.Connection.Session, nil
}

func (c ToolContext) Speech() (ports.SpeechReader, error) {
	if c.Connection == nil || c.Connection.Speech == nil {
		return nil, c.missing(entities.FeatureQuerySpeech)
	}
	return c.Connection.Speech, nil
}

func (c ToolContext) Braille() (ports.BrailleReader, error) {
	if c.Connection == nil || c.Connection.Braille == nil {
		return nil, c.missing(entities.FeatureQueryBraille)
	}
	return c.Connection.Braille, nil
}

func (c ToolContext) Gestures() (ports.GestureSender, error) {
	if c.Connection == nil || c.Connection.Gestures == nil {
		return nil, c.missing(entities.FeatureInputKeys)
	}
	return c.Connection.Gestures, nil
}

func (c ToolContext) Focus() (ports.FocusInspector, error) {
	if c.Connection == nil || c.Connection.Focus == nil {
		return nil, c.missing(entities.FeatureQueryFocus)
	}
	return c.Connection.Focus, nil
}

func (c ToolContext) State() (ports.StateInspector, error) {
	if c.Connection == nil || c.Connection.State == nil {
		return nil, c.missing(entities.FeatureQueryState)
	}
	return c.Connection.State, nil
}

func (c ToolContext) Document() (ports.DocumentReader, error) {
	if c.Connection == nil || c.Connection.Document == nil {
		return nil, c.missing(entities.FeatureQueryPage)
	}
	return c.Connection.Document, nil
}

// StateWriter's limits on what may be set are per field, at the bridge.
func (c ToolContext) StateWriter() (ports.StateWriter, error) {
	if c.Connection == nil || c.Connection.StateWrite == nil {
		return nil, c.missing(entities.FeatureControlState)
	}
	return c.Connection.StateWrite, nil
}

func (c ToolContext) ConfigInspector() (ports.ConfigInspector, error) {
	if c.Connection == nil || c.Connection.ConfigRead == nil {
		return nil, c.missing(entities.FeatureQueryConfig)
	}
	return c.Connection.ConfigRead, nil
}

func (c ToolContext) ConfigSetter() (ports.ConfigSetter, error) {
	if c.Connection == nil || c.Connection.ConfigWrite == nil {
		return nil, c.missing(entities.FeatureControlConfig)
	}
	return c.Connection.ConfigWrite, nil
}

func (c ToolContext) Announcer() (ports.Announcer, error) {
	if c.Connection == nil || c.Connection.Announcer == nil {
		return nil, c.missing(entities.FeatureInteractAnnounce)
	}
	return c.Connection.Announcer, nil
}

func (c ToolContext) Asker() (ports.Asker, error) {
	if c.Connection == nil || c.Connection.Asker == nil {
		return nil, c.missing(entities.FeatureInteractAsk)
	}
	return c.Connection.Asker, nil
}

func (c ToolContext) Text() (ports.TextTyper, error) {
	if c.Connection == nil || c.Connection.Text == nil {
		return nil, c.missing(entities.FeatureInputText)
	}
	return c.Connection.Text, nil
}

func (c ToolContext) ReaderLog() (ports.LogReader, error) {
	if c.Connection == nil || c.Connection.ReaderLog == nil {
		return nil, c.missing(entities.FeatureQueryLog)
	}
	return c.Connection.ReaderLog, nil
}

func (c ToolContext) LogLevelSetter() (ports.LogLevelSetter, error) {
	if c.Connection == nil || c.Connection.LogLevel == nil {
		return nil, c.missing(entities.FeatureControlLogLevel)
	}
	return c.Connection.LogLevel, nil
}

func (c ToolContext) Listener() (ports.UserListener, error) {
	if c.Connection == nil || c.Connection.Listener == nil {
		return nil, c.missing(entities.FeatureInteractListen)
	}
	return c.Connection.Listener, nil
}

func (c ToolContext) missing(feature entities.Feature) *FeatureError {
	failure := &FeatureError{Tool: c.Tool, Feature: feature}
	if c.Connection != nil {
		failure.Reader = c.Connection.Session.Reader.Name
		session := c.Connection.Session
		failure.Observe = session.Control == entities.ControlObserve && session.Features.Has(feature)
	}
	return failure
}
