// screenreader-mcp domain -- the Tool interface, CodedFailure and FeatureError.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: the interface every tool controller implements, plus its signalling types.
// IMPLEMENTED BY: one file per tool in this directory.
// LISTED BY: registry.go. RUN BY: dispatcher.go. BOUND BY: adapters/mcp.
package tools

import (
	"encoding/json"
	"fmt"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

// Implementations are stateless singletons; all per-call state arrives in the ToolContext.
type Tool interface {
	Name() string

	// Feature is empty for an ungated tool.
	Feature() entities.Feature

	Description() string

	InputSchema() json.RawMessage

	// OutputSchema describes a successful result; the SDK does not check results against it, so output_schema_test.go does.
	OutputSchema() json.RawMessage

	// params may be nil: a client calling a no-parameter tool sends no arguments at all.
	Execute(ctx ToolContext, params json.RawMessage) (any, error)
}

// CodedFailure is a failure an agent can branch on without reading its sentence: a code, and that code's facts.
// A failure that implements nothing here is reported with the code FailureFailed.
type CodedFailure interface {
	error
	FailureCode() string
	// FailureDetails may be nil.
	FailureDetails() map[string]string
}

// The codes a tool failure carries, besides those a bridge sends through as its own.
const (
	FailureFeatureNotOffered = "featureNotOffered"
	FailureNotConnected      = "notConnected"
	FailureObserveOnly       = "observeOnly"
	FailureFailed            = "failed"
)

// FeatureError is a call for a feature the live reader did not list, or for a gated tool while no reader is connected.
type FeatureError struct {
	Tool string

	// Feature is empty when the tool is ungated and the problem is that nothing is connected.
	Feature entities.Feature

	// Reader is empty when no reader is connected.
	Reader string

	// Step is the plan step that needed it, counting from 1, or 0 for an ordinary call.
	Step int

	// Observe is set when the reader listed the feature and this observe-only session was handed no port for it.
	Observe bool
}

func (e *FeatureError) Error() string {
	if e.Observe {
		return fmt.Sprintf(
			"%s moves the machine, and this session was opened with control observe: reconnect with control full "+
				"to use it, if the person at the reader agrees",
			e.Tool)
	}
	if e.Reader == "" {
		return fmt.Sprintf(
			"%s needs a connected reader, and none is: call connect_reader first",
			e.Tool)
	}
	if e.Step > 0 {
		return fmt.Sprintf(
			"%s step %d needs the %q feature, which the connected reader %q "+
				"does not offer; the plan was refused whole and nothing was delivered",
			e.Tool, e.Step, e.Feature, e.Reader)
	}
	return fmt.Sprintf(
		"%s needs the %q feature, which the connected reader %q does not offer: %s",
		e.Tool, e.Feature, e.Reader, e.Feature.Meaning())
}

func (e *FeatureError) FailureCode() string {
	if e.Observe {
		return FailureObserveOnly
	}
	if e.Reader == "" {
		return FailureNotConnected
	}
	return FailureFeatureNotOffered
}

func (e *FeatureError) FailureDetails() map[string]string {
	if e.Reader == "" {
		return nil
	}
	return map[string]string{"feature": string(e.Feature)}
}
