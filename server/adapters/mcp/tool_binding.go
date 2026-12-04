// screenreader-mcp adapters -- binding a domain Tool to the SDK.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter mapping a domain Tool onto the go-sdk's non-generic registration, and a tool result onto an MCP call result.
// BUILT BY / USED BY: sdk_server.go, the only caller.
package mcp

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"

	sdk "github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers/tools"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

// declare takes both schemas from the tool; the SDK does not validate results against the output schema on this path.
func declare(tool tools.Tool) *sdk.Tool {
	return &sdk.Tool{
		Name:         tool.Name(),
		Description:  precondition(tool) + tool.Description(),
		InputSchema:  tool.InputSchema(),
		OutputSchema: tool.OutputSchema(),
	}
}

// precondition is the sentence a gated tool's description opens with.
func precondition(tool tools.Tool) string {
	feature := tool.Feature()
	switch feature {
	case "":
		return ""
	case entities.GatedByItsSteps:
		return "REQUIRES A CONNECTED READER, but no one fixed feature: what this needs " +
			"depends on what you send it, and the whole request is checked against the " +
			"features the reader listed BEFORE any of it is delivered. A request naming " +
			"something the reader cannot do is refused entire, saying which part of it " +
			"asked -- read screenreader://tools, or the summary connect_reader returns, to " +
			"see what this reader can do. "
	}
	return "REQUIRES A CONNECTED READER that listed the `" + string(feature) +
		"` feature -- call connect_reader first; its summary says what this reader " +
		"does not offer. Calling it without that answers an error naming what is " +
		"missing, never a wrong result. "
}

// validateSchema checks both schemas at startup, because the SDK panics on a non-object schema when the tool is added.
func validateSchema(tool tools.Tool) error {
	if err := validateObjectSchema(tool.Name(), "input", tool.InputSchema()); err != nil {
		return err
	}
	return validateObjectSchema(tool.Name(), "output", tool.OutputSchema())
}

func validateObjectSchema(tool, which string, declared json.RawMessage) error {
	var schema map[string]any
	if err := json.Unmarshal(declared, &schema); err != nil {
		return fmt.Errorf("tool %q: its %s schema is not valid JSON: %w", tool, which, err)
	}
	if schema["type"] != "object" {
		return fmt.Errorf(`tool %q: its %s schema must have "type": "object", got %v`,
			tool, which, schema["type"])
	}
	return nil
}

// handlerFor abandons the call when the agent cancels it or when the client is gone.
func handlerFor(dispatch *tools.Dispatcher, name string, gone <-chan struct{}) sdk.ToolHandler {
	return func(ctx context.Context, request *sdk.CallToolRequest) (*sdk.CallToolResult, error) {
		call, cancel := context.WithCancel(ctx)
		defer cancel()
		go func() {
			select {
			case <-gone:
				cancel()
			case <-call.Done():
			}
		}()
		return callResult(dispatch.ExecuteUntil(call.Done(), name, request.Params.Arguments))
	}
}

// callResult maps a tool failure to a result with IsError: its sentence, for reading, then a JSON block to branch on.
// The block cannot be StructuredContent, which a client checks against the tool's success schema.
func callResult(value any, failure error) (*sdk.CallToolResult, error) {
	if failure != nil {
		// A wiring mistake is ours, so it surfaces as a protocol error.
		if errors.Is(failure, tools.ErrUnknownTool) {
			return nil, failure
		}
		block, err := json.Marshal(failureBlock(failure))
		if err != nil {
			return nil, fmt.Errorf("encoding the failure: %w", err)
		}
		return &sdk.CallToolResult{
			Content: []sdk.Content{
				&sdk.TextContent{Text: failure.Error()},
				&sdk.TextContent{Text: string(block)},
			},
			IsError: true,
		}, nil
	}

	encoded, err := json.Marshal(value)
	if err != nil {
		return nil, fmt.Errorf("encoding the tool result: %w", err)
	}
	return &sdk.CallToolResult{
		Content:           []sdk.Content{&sdk.TextContent{Text: string(encoded)}},
		StructuredContent: value,
	}, nil
}

// failureBlock is {"error": code} plus the code's details; a detail never overwrites the code.
func failureBlock(failure error) map[string]string {
	block := map[string]string{}
	code := tools.FailureFailed
	var coded tools.CodedFailure
	if errors.As(failure, &coded) {
		code = coded.FailureCode()
		for key, value := range coded.FailureDetails() {
			block[key] = value
		}
	}
	block["error"] = code
	return block
}
