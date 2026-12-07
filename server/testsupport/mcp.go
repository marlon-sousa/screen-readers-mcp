// screenreader-mcp testsupport -- a real MCP client driving the real server.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: test scaffolding assembling the whole production stack with only the bridge faked, reached over loopback TLS
// through a paired user directory of its own.
// USED BY: server/tests/integration/ and the conformance tier.
package testsupport

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"sync"
	"testing"
	"time"

	sdk "github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/marlon-sousa/screen-readers-mcp/server/wiring"
)

type MCPHarness struct {
	Session *sdk.ClientSession

	// Nil when the server under test is a separate process, as in the conformance tier.
	Server        *wiring.Server
	ServerSession *sdk.ServerSession

	// DropClient ends the client's stream at once, as a client process dying does, with calls still in flight; nil
	// when the server under test is a separate process.
	DropClient func()

	// Nil when the bridge is real.
	Bridge *FakeBridge

	ToolsChanged chan struct{}
}

func StartMCP(t *testing.T, options BridgeOptions) *MCPHarness {
	t.Helper()

	bridge := NewFakeBridge(options)
	listener := ListenTLS(t, bridge, TLSOptions{})

	server, err := wiring.Build(wiring.Options{UserDir: PairedUserDir(t, "nvda", listener), NoUpdateCheck: true})
	if err != nil {
		t.Fatalf("building the server: %v", err)
	}
	t.Cleanup(server.Connection.Close)

	ctx := context.Background()
	clientTransport, serverTransport := sdk.NewInMemoryTransports()

	serverSession, err := server.MCP.Connect(ctx, serverTransport)
	if err != nil {
		t.Fatalf("connecting the server: %v", err)
	}
	t.Cleanup(func() { _ = serverSession.Close() })

	droppable := &droppableTransport{Transport: clientTransport}
	harness := AttachMCP(t, droppable)
	harness.Server = server
	harness.ServerSession = serverSession
	harness.DropClient = droppable.drop
	harness.Bridge = bridge
	return harness
}

func AttachMCP(t *testing.T, transport sdk.Transport) *MCPHarness {
	t.Helper()

	changed := make(chan struct{}, 32)
	client := sdk.NewClient(&sdk.Implementation{Name: "test-client", Version: "0"}, &sdk.ClientOptions{
		ToolListChangedHandler: func(context.Context, *sdk.ToolListChangedRequest) {
			// Non-blocking, so a test that ignores the notification cannot deadlock the SDK's reader.
			select {
			case changed <- struct{}{}:
			default:
			}
		},
	})

	session, err := client.Connect(context.Background(), transport, nil)
	if err != nil {
		t.Fatalf("connecting the client: %v", err)
	}
	t.Cleanup(func() { _ = session.Close() })

	return &MCPHarness{Session: session, ToolsChanged: changed}
}

// PairedUserDir writes what `pair` would: readers.json naming the TLS bridge, and credentials.json holding its
// password.
func PairedUserDir(t *testing.T, name string, bridge *TLSBridge) string {
	t.Helper()
	dir := t.TempDir()
	readers := map[string]any{"readers": []any{map[string]any{
		"name": name,
		"endpoints": []any{map[string]string{
			"address":    bridge.Endpoint.String(),
			"pin":        bridge.Endpoint.Pin.String(),
			"credential": bridge.Endpoint.Credential,
		}},
	}}}
	writeJSON(t, filepath.Join(dir, "readers.json"), readers)
	writeJSON(t, filepath.Join(dir, "credentials.json"), map[string]string{bridge.Endpoint.Credential: bridge.Password})
	return dir
}

func writeJSON(t *testing.T, path string, value any) {
	t.Helper()
	encoded, err := json.Marshal(value)
	if err != nil {
		t.Fatalf("encoding %s: %v", path, err)
	}
	if err := os.WriteFile(path, encoded, 0o600); err != nil {
		t.Fatalf("writing %s: %v", path, err)
	}
}

func (h *MCPHarness) ToolNames(t *testing.T) []string {
	t.Helper()
	listing, err := h.Session.ListTools(context.Background(), nil)
	if err != nil {
		t.Fatalf("tools/list: %v", err)
	}
	names := make([]string, 0, len(listing.Tools))
	for _, tool := range listing.Tools {
		names = append(names, tool.Name)
	}
	return names
}

func (h *MCPHarness) Advertises(t *testing.T, name string) bool {
	t.Helper()
	for _, advertised := range h.ToolNames(t) {
		if advertised == name {
			return true
		}
	}
	return false
}

type ToolResult struct {
	Text string

	IsError bool

	// Failure is the JSON block a failed call carries after its sentence; nil on success.
	Failure map[string]string
}

func (h *MCPHarness) Call(t *testing.T, name string, arguments map[string]any) ToolResult {
	t.Helper()
	result, err := h.Session.CallTool(context.Background(), &sdk.CallToolParams{
		Name: name, Arguments: arguments,
	})
	if err != nil {
		t.Fatalf("tools/call %s: %v", name, err)
	}
	answer := ToolResult{IsError: result.IsError}
	if len(result.Content) > 0 {
		if text, ok := result.Content[0].(*sdk.TextContent); ok {
			answer.Text = text.Text
		}
	}
	if result.IsError {
		if len(result.Content) != 2 {
			t.Fatalf("tools/call %s failed with %d content blocks, want the sentence and the JSON block",
				name, len(result.Content))
		}
		block, ok := result.Content[1].(*sdk.TextContent)
		if !ok {
			t.Fatalf("tools/call %s: the failure's second block is not text", name)
		}
		if err := json.Unmarshal([]byte(block.Text), &answer.Failure); err != nil {
			t.Fatalf("tools/call %s: the failure's JSON block %q: %v", name, block.Text, err)
		}
	}
	return answer
}

func (h *MCPHarness) CallExpectingProtocolError(t *testing.T, name string) error {
	t.Helper()
	_, err := h.Session.CallTool(context.Background(), &sdk.CallToolParams{Name: name})
	if err == nil {
		t.Fatalf("tools/call %s succeeded; a protocol error was expected", name)
	}
	return err
}

func (r ToolResult) Decode(t *testing.T, into any) {
	t.Helper()
	if r.IsError {
		t.Fatalf("the call failed: %s", r.Text)
	}
	if err := json.Unmarshal([]byte(r.Text), into); err != nil {
		t.Fatalf("decoding %s: %v", r.Text, err)
	}
}

func (h *MCPHarness) Connect(t *testing.T) ToolResult {
	t.Helper()
	return h.ConnectAs(t, "user")
}

func (h *MCPHarness) ConnectAs(t *testing.T, persona string) ToolResult {
	t.Helper()
	return h.Call(t, "connect_reader", map[string]any{
		"reader": "nvda", "mode": "silent", "persona": persona,
	})
}

// ConnectObserving opens a live observe-only session as the user persona.
func (h *MCPHarness) ConnectObserving(t *testing.T) ToolResult {
	t.Helper()
	return h.Call(t, "connect_reader", map[string]any{
		"reader": "nvda", "mode": "live", "persona": "user", "control": "observe",
	})
}

func (h *MCPHarness) ReadInfo(t *testing.T) map[string]any {
	t.Helper()
	return h.ReadResource(t, "screenreader://info")
}

func (h *MCPHarness) ReadSessionRecord(t *testing.T) map[string]any {
	t.Helper()
	return h.ReadResource(t, "screenreader://session-record")
}

func (h *MCPHarness) ResourceURIs(t *testing.T) []string {
	t.Helper()
	listing, err := h.Session.ListResources(context.Background(), nil)
	if err != nil {
		t.Fatalf("resources/list: %v", err)
	}
	uris := make([]string, 0, len(listing.Resources))
	for _, resource := range listing.Resources {
		uris = append(uris, resource.URI)
	}
	return uris
}

func (h *MCPHarness) ReadGuidance(t *testing.T) string {
	t.Helper()
	return h.ReadResourceText(t, "screenreader://guidance")
}

func (h *MCPHarness) ReadReaderGuidance(t *testing.T) string {
	t.Helper()
	return h.ReadResourceText(t, "screenreader://reader-guidance")
}

func (h *MCPHarness) ReadResourceText(t *testing.T, uri string) string {
	t.Helper()
	read, err := h.Session.ReadResource(context.Background(), &sdk.ReadResourceParams{URI: uri})
	if err != nil {
		t.Fatalf("reading %s: %v", uri, err)
	}
	return read.Contents[0].Text
}

func (h *MCPHarness) ReadResource(t *testing.T, uri string) map[string]any {
	t.Helper()
	read, err := h.Session.ReadResource(context.Background(), &sdk.ReadResourceParams{URI: uri})
	if err != nil {
		t.Fatalf("reading %s: %v", uri, err)
	}
	var document map[string]any
	if err := json.Unmarshal([]byte(read.Contents[0].Text), &document); err != nil {
		t.Fatalf("decoding %s: %v", uri, err)
	}
	return document
}

// The settle is a real timeout because it waits on the SDK's own scheduling, which no injected clock reaches.
func (h *MCPHarness) AssertNoToolsChanged(t *testing.T) {
	t.Helper()
	select {
	case <-h.ToolsChanged:
		t.Error("the server emitted tools/list_changed; the advertised list must be a constant")
	case <-time.After(250 * time.Millisecond):
	}
}

type droppableTransport struct {
	sdk.Transport

	mu   sync.Mutex
	conn sdk.Connection
}

func (t *droppableTransport) Connect(ctx context.Context) (sdk.Connection, error) {
	conn, err := t.Transport.Connect(ctx)
	t.mu.Lock()
	t.conn = conn
	t.mu.Unlock()
	return conn, err
}

func (t *droppableTransport) drop() {
	t.mu.Lock()
	defer t.mu.Unlock()
	if t.conn != nil {
		_ = t.conn.Close()
	}
}
