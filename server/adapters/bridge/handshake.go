// screenreader-mcp adapters -- Handshake: the SessionDialer.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter implementing the SessionDialer port: tries a reader's endpoints in order and completes `hello` with the first that answers.
// BUILT BY: wiring/wiring.go.
// USED BY: the connection controller, only when an agent asks to connect.
package bridge

import (
	"errors"
	"fmt"

	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

// ControlNotHonouredError is a bridge that was asked for an observe-only session and answered otherwise, which an
// older bridge does by ignoring the field. The remedy is updating the bridge, so no other endpoint is tried.
type ControlNotHonouredError struct {
	Confirmed entities.ControlMode
}

func (e *ControlNotHonouredError) Error() string {
	return fmt.Sprintf(
		"this bridge did not confirm an observe-only session (it answered control %q): it predates the control field, "+
			"so connecting would leave the agent able to move the machine; update the bridge or connect with control full",
		e.Confirmed,
	)
}

// DialerFactory turns an endpoint into a way to reach it.
type DialerFactory func(entities.Endpoint) (adapterports.Dialer, error)

// Handshake dials and completes `hello`.
type Handshake struct {
	dialerFor DialerFactory
	clock     ports.Clock
	log       ports.Log
}

var _ ports.SessionDialer = (*Handshake)(nil)

func NewHandshake(dialerFor DialerFactory, clock ports.Clock, log ports.Log) *Handshake {
	return &Handshake{dialerFor: dialerFor, clock: clock, log: log}
}

// Dial tries each of the reader's endpoints in declared order.
func (h *Handshake) Dial(reader entities.ConfiguredReader, opts ports.SessionOptions) (*ports.ReaderConnection, error) {
	if opts.Mode == "" {
		return nil, errors.New("capture mode is required")
	}
	if len(reader.Endpoints) == 0 {
		return nil, fmt.Errorf("reader %q has no configured endpoints", reader.Name)
	}

	var failures []error
	for _, endpoint := range reader.Endpoints {
		connection, err := h.dialOne(endpoint, opts)
		if err == nil {
			h.log.Infof("connected to %q over %s", connection.Session.Reader.Name, endpoint)
			return connection, nil
		}

		if isFinalAnswer(err) {
			// A bridge answered, or the wrong one did; trying another endpoint would bury that answer.
			var closed *ClosedAtOnceError
			if errors.As(err, &closed) {
				h.log.Debugf("reader %q: endpoint %s closed at once: %v", reader.Name, endpoint, closed.Cause)
			}
			return nil, fmt.Errorf("reader %q at %s: %w", reader.Name, endpoint, err)
		}
		h.log.Debugf("reader %q: endpoint %s did not answer: %v", reader.Name, endpoint, err)
		failures = append(failures, fmt.Errorf("%s: %w", endpoint, err))
	}
	return nil, fmt.Errorf("reader %q: no endpoint answered: %w", reader.Name, errors.Join(failures...))
}

func isFinalAnswer(err error) bool {
	var mismatch *ports.ProtocolMismatchError
	var refused *RefusedError
	var pin *entities.PinMismatchError
	var closed *ClosedAtOnceError
	var answered *BridgeError
	var control *ControlNotHonouredError
	return errors.As(err, &mismatch) || errors.As(err, &refused) || errors.As(err, &pin) || errors.As(err, &closed) ||
		errors.As(err, &answered) || errors.As(err, &control)
}

// dialOne opens one endpoint and completes the handshake over it.
func (h *Handshake) dialOne(endpoint entities.Endpoint, opts ports.SessionOptions) (*ports.ReaderConnection, error) {
	dial, err := h.dialerFor(endpoint)
	if err != nil {
		return nil, err
	}
	transport, err := dial()
	if err != nil {
		return nil, err
	}
	client := NewJSONLinesClient(transport, h.clock, h.log)
	connection, err := h.hello(client, endpoint, opts)
	if err != nil {
		_ = client.Close()
		return nil, err
	}
	return connection, nil
}

// hello sends the handshake and turns its reply into domain vocabulary.
func (h *Handshake) hello(client *JSONLinesClient, endpoint entities.Endpoint, opts ports.SessionOptions) (*ports.ReaderConnection, error) {
	params := wire.HelloParams{
		Mode:            wire.CaptureMode(opts.Mode),
		ProtocolVersion: wire.ProtocolVersion,
	}
	if opts.LogLevel != nil {
		level := wire.LogLevel(*opts.LogLevel)
		params.LogLevel = &level
	}
	// Nil stays off the params so the bridge applies its own per-mode default.
	if opts.Normalize != nil {
		normalize := *opts.Normalize
		params.Normalize = &normalize
	}
	if opts.Persona != "" {
		// A bridge that does not recognise the persona must degrade rather than refuse the handshake.
		persona := opts.Persona.String()
		params.Persona = &persona
	}

	// Sent only for observe: a full session's hello stays byte-identical to what an older bridge expects.
	if opts.Control == entities.ControlObserve {
		control := wire.ControlModeObserve
		params.Control = &control
	}

	var result wire.HelloResult
	if err := client.call(wire.CommandHello, params, &result, DefaultCallTimeout); err != nil {
		if errors.Is(err, ErrConnectionLost) {
			return nil, &ClosedAtOnceError{Cause: err}
		}
		return nil, err
	}

	if !wire.Supports(result.ProtocolVersion) {
		return nil, &ports.ProtocolMismatchError{
			BridgeVersion:  result.ProtocolVersion,
			ServerVersions: wire.SupportedVersions(),
		}
	}

	// Fails closed: a bridge that predates the field ignores it and answers full, which would leave an agent
	// believing it could only watch while it could type.
	confirmed := entities.ControlFull
	if result.Control != nil {
		confirmed = entities.ControlMode(*result.Control)
	}
	if opts.Control == entities.ControlObserve && confirmed != entities.ControlObserve {
		return nil, &ControlNotHonouredError{Confirmed: confirmed}
	}

	listed := make([]string, len(result.Features))
	for i, feature := range result.Features {
		// Unknown names are kept so `screenreader://info` describes the reader honestly.
		listed[i] = string(feature)
	}
	features := entities.NewSet(listed)
	client.listFeatures(features)

	session := entities.ReaderSession{
		Reader: entities.ReaderIdentity{
			Name:    result.Reader.Name,
			Version: result.Reader.Version,
		},
		Machine: entities.Machine{
			Platform:        string(result.Machine.Platform),
			PlatformVersion: result.Machine.PlatformVersion,
			Language:        result.Machine.Language,
			KeyboardLayout:  result.Machine.KeyboardLayout,
		},
		Features: features,
		Mode:     entities.CaptureMode(result.Mode),
		Control:  confirmed,
		// The persona the agent declared, not one the bridge confirmed.
		Persona:         opts.Persona,
		Synth:           result.Synth,
		LogPath:         result.LogPath,
		BridgeVersion:   derefOr(result.BridgeVersion, ""),
		ProtocolVersion: result.ProtocolVersion,
	}
	// Nil means the bridge did not send the field, which differs from "not capped".
	if result.SilenceCap != nil {
		session.SilenceCap = &entities.SilenceCap{
			Enabled:   result.SilenceCap.Enabled,
			WarnAfter: result.SilenceCap.WarnAfterSeconds,
			LiftAfter: result.SilenceCap.LiftAfterSeconds,
		}
	}

	// Nil is preserved: "this bridge does not say" is a third answer the sentence renderer handles.
	if result.Attended != nil {
		attended := *result.Attended
		session.Attended = &attended
	}

	for _, entry := range result.Normalized {
		session.Normalized = append(session.Normalized, entities.NormalizedSetting{
			KeyPath:  entry.KeyPath,
			Previous: entry.Previous,
			Current:  entry.Current,
			Why:      entry.Why,
		})
	}

	connection := &ports.ReaderConnection{
		Session:   session,
		Endpoint:  endpoint,
		Lifecycle: client,
	}
	// A port is handed over only when the reader listed its feature, so a missing feature yields a nil collaborator.
	// An observe session is handed none of the six that move the machine, so those tools are never usable in it.
	moves := confirmed != entities.ControlObserve
	if features.Has(entities.FeatureQuerySpeech) {
		connection.Speech = client
	}
	if features.Has(entities.FeatureQueryBraille) {
		connection.Braille = client
	}
	if moves && features.Has(entities.FeatureInputKeys) {
		connection.Gestures = client
	}
	if moves && features.Has(entities.FeatureInputText) {
		connection.Text = client
	}
	if features.Has(entities.FeatureQueryFocus) {
		connection.Focus = client
	}
	if features.Has(entities.FeatureQueryState) {
		connection.State = client
	}
	if moves && features.Has(entities.FeatureControlState) {
		connection.StateWrite = client
	}
	if features.Has(entities.FeatureQueryConfig) {
		connection.ConfigRead = client
	}
	if moves && features.Has(entities.FeatureControlConfig) {
		connection.ConfigWrite = client
	}
	if features.Has(entities.FeatureQueryLog) {
		connection.ReaderLog = client
	}
	if moves && features.Has(entities.FeatureControlLogLevel) {
		connection.LogLevel = client
	}
	if features.Has(entities.FeatureInteractAnnounce) {
		connection.Announcer = client
	}
	if moves && features.Has(entities.FeatureInteractAsk) {
		connection.Asker = client
	}
	if features.Has(entities.FeatureInteractListen) {
		connection.Listener = client
	}
	if features.Has(entities.FeatureQueryGuidance) {
		connection.Guidance = client
	}
	if features.Has(entities.FeatureQueryPage) {
		connection.Document = client
	}
	// Absent from an older bridge, in which case the controller falls back to a getGuidance round trip.
	if result.Guidance != nil {
		connection.GuidanceDocument = &entities.ReaderGuidanceDocument{
			Reader:     result.Reader.Name,
			Persona:    entities.Persona(result.Guidance.Persona),
			Recognised: result.Guidance.Recognised,
			Text:       result.Guidance.Text,
		}
	}
	return connection, nil
}

// derefOr reads an optional wire field; nil means the bridge did not send it.
func derefOr(value *string, fallback string) string {
	if value == nil {
		return fallback
	}
	return *value
}
