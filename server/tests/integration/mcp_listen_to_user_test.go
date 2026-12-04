//go:build integration

// screenreader-mcp tests -- the person speaks first, over MCP.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: integration scenario: a waiting listen_to_user beside other tools, and the floor's refusals, with everything
// below the MCP client real except the bridge, which serves one request at a time as the real one does.
package integration_test

import (
	"context"
	"encoding/json"
	"slices"
	"sync"
	"testing"
	"time"

	sdk "github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

// person is the bridge's conversation: what pings report, what listenToUser returns, and what the floor refuses.
type person struct {
	bridge *testsupport.FakeBridge

	mu    sync.Mutex
	state wire.ConversationState
	queue []wire.UserMessage
}

func seatPerson(bridge *testsupport.FakeBridge) *person {
	p := &person{bridge: bridge}
	p.set(wire.ConversationStateIdle, nil)
	bridge.Handle(wire.CommandListenToUser, func(json.RawMessage) (any, error) {
		p.mu.Lock()
		defer p.mu.Unlock()
		heard := wire.ListenToUserResult{State: wire.ConversationStateIdle, Messages: p.queue}
		if heard.Messages == nil {
			heard.Messages = []wire.UserMessage{}
		}
		if p.state == wire.ConversationStateTyping {
			heard.State = p.state
		}
		p.queue = nil
		p.state = heard.State
		bridge.SetConversation(p.state)
		return heard, nil
	})
	return p
}

func (p *person) set(state wire.ConversationState, message *wire.UserMessage) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.state = state
	if message != nil {
		p.queue = append(p.queue, *message)
	}
	p.bridge.SetConversation(state)
}

func (p *person) types() { p.set(wire.ConversationStateTyping, nil) }
func (p *person) sends(text string) {
	p.set(wire.ConversationStateSent, &wire.UserMessage{Text: text, SentAt: "12:00:00.000"})
}
func (p *person) current() wire.ConversationState {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.state
}

// refusal is what a bridge holding the floor answers to any command that is not exempt; its words are deliberately
// not the server's, so a test can tell whose reached the agent.
func (p *person) refusal() error {
	switch p.current() {
	case wire.ConversationStateTyping:
		return &testsupport.Refusal{Code: wire.ErrorCodeUserIsTyping, Message: "BRIDGE WORDS: typing"}
	case wire.ConversationStateSent:
		return &testsupport.Refusal{Code: wire.ErrorCodeListenFirst, Message: "BRIDGE WORDS: sent"}
	}
	return nil
}

func gestureHandler(p *person, pressing time.Duration) func(json.RawMessage) (any, error) {
	return func(json.RawMessage) (any, error) {
		if refused := p.refusal(); refused != nil {
			return nil, refused
		}
		time.Sleep(pressing)
		return wire.GestureResult{Pressed: []wire.GesturePress{{Gesture: "tab"}}}, nil
	}
}

type listened struct {
	State    string `json:"state"`
	Messages []struct {
		Text string `json:"text"`
	} `json:"messages"`
}

// eventually polls in real time, because what it waits on is the SDK's and the bridge's scheduling.
func eventually(t *testing.T, what string, condition func() bool) {
	t.Helper()
	deadline := time.Now().Add(10 * time.Second)
	for !condition() {
		if time.Now().After(deadline) {
			t.Fatalf("timed out waiting until %s", what)
		}
		time.Sleep(20 * time.Millisecond)
	}
}

func count(commands []wire.Command, wanted wire.Command) int {
	n := 0
	for _, command := range commands {
		if command == wanted {
			n++
		}
	}
	return n
}

func TestListenToUserAndPressGestureRunConcurrently(t *testing.T) {
	h := testsupport.StartMCP(t, nvda(testsupport.EveryWireFeature()...))
	someone := seatPerson(h.Bridge)
	h.Bridge.Handle(wire.CommandPressGesture, gestureHandler(someone, 300*time.Millisecond))
	if got := h.Connect(t); got.IsError {
		t.Fatalf("connect_reader: %s", got.Text)
	}

	type answer struct {
		result *sdk.CallToolResult
		err    error
		took   time.Duration
	}
	answered := make(chan answer, 1)
	started := time.Now()
	go func() {
		result, err := h.Session.CallTool(context.Background(), &sdk.CallToolParams{
			Name: "listen_to_user", Arguments: map[string]any{"timeout": 30},
		})
		answered <- answer{result: result, err: err, took: time.Since(started)}
	}()

	eventually(t, "the listen is polling", func() bool { return count(h.Bridge.Received(), wire.CommandPing) >= 2 })

	pressed := h.Call(t, "press_gesture", map[string]any{"gestures": []string{"tab"}})
	if pressed.IsError {
		t.Fatalf("press_gesture while a listen waited: %s", pressed.Text)
	}
	select {
	case early := <-answered:
		t.Fatalf("listen_to_user returned while nothing was sent: %+v", early)
	default:
	}

	afterPress := len(h.Bridge.Received())
	eventually(t, "the listen polls again after the press", func() bool {
		return count(h.Bridge.Received()[afterPress:], wire.CommandPing) >= 2
	})

	someone.sends("Stop what you're doing")

	var got answer
	select {
	case got = <-answered:
	case <-time.After(10 * time.Second):
		t.Fatal("listen_to_user did not return after the person sent a message")
	}
	if got.err != nil {
		t.Fatalf("listen_to_user: %v", got.err)
	}
	if got.took >= 30*time.Second {
		t.Errorf("listen_to_user took %v, which is its whole timeout: it did not notice the message", got.took)
	}
	text := got.result.Content[0].(*sdk.TextContent).Text
	if got.result.IsError {
		t.Fatalf("listen_to_user failed: %s", text)
	}
	var heard listened
	if err := json.Unmarshal([]byte(text), &heard); err != nil {
		t.Fatalf("decoding %s: %v", text, err)
	}
	if len(heard.Messages) != 1 || heard.Messages[0].Text != "Stop what you're doing" {
		t.Errorf("messages = %+v, want the one the person sent", heard.Messages)
	}

	received := h.Bridge.Received()
	pressAt := slices.Index(received, wire.CommandPressGesture)
	if pressAt < 0 || count(received[:pressAt], wire.CommandPing) == 0 || count(received[pressAt:], wire.CommandPing) == 0 {
		t.Errorf("the bridge saw %v; want the listen's pings on both sides of the press, one request at a time",
			received)
	}
}

func TestAWaitingListenEndsWithItsClient(t *testing.T) {
	h := testsupport.StartMCP(t, nvda(testsupport.EveryWireFeature()...))
	seatPerson(h.Bridge)
	if got := h.Connect(t); got.IsError {
		t.Fatalf("connect_reader: %s", got.Text)
	}

	go func() {
		_, _ = h.Session.CallTool(context.Background(), &sdk.CallToolParams{
			Name: "listen_to_user", Arguments: map[string]any{"timeout": 3600},
		})
	}()
	eventually(t, "the listen is polling", func() bool { return count(h.Bridge.Received(), wire.CommandPing) >= 2 })

	h.DropClient()
	ended := make(chan error, 1)
	go func() { ended <- h.ServerSession.Wait() }()
	select {
	case <-ended:
	case <-time.After(10 * time.Second):
		t.Fatal("the server session outlived its client while a listen waited, holding the reader")
	}
}

func TestTheFloorRefusesOtherToolsUntilTheAgentListens(t *testing.T) {
	h := testsupport.StartMCP(t, nvda(testsupport.EveryWireFeature()...))
	someone := seatPerson(h.Bridge)
	h.Bridge.Handle(wire.CommandPressGesture, gestureHandler(someone, 0))
	if got := h.Connect(t); got.IsError {
		t.Fatalf("connect_reader: %s", got.Text)
	}
	press := func() testsupport.ToolResult {
		return h.Call(t, "press_gesture", map[string]any{"gestures": []string{"tab"}})
	}

	someone.types()
	if refused := press(); !refused.IsError ||
		refused.Text != "The user is typing a message to you. Wait for it with listen_to_user." ||
		refused.Failure["error"] != "userIsTyping" {
		t.Errorf("press_gesture while the person typed = %+v, want the server's typing refusal", refused)
	}

	someone.sends("Wait, I'm checking something")
	if refused := press(); !refused.IsError ||
		refused.Text != "First, listen to the message the user has sent, with listen_to_user." ||
		refused.Failure["error"] != "listenFirst" {
		t.Errorf("press_gesture after the person sent = %+v, want the server's listen-first refusal", refused)
	}
	if status := h.Call(t, "status", nil); status.IsError {
		t.Errorf("a refusal ended the session: %s", status.Text)
	}

	var heard listened
	h.Call(t, "listen_to_user", map[string]any{"timeout": 0}).Decode(t, &heard)
	if len(heard.Messages) != 1 || heard.Messages[0].Text != "Wait, I'm checking something" || heard.State != "idle" {
		t.Errorf("listen_to_user = %+v, want the message and the floor released", heard)
	}

	if pressed := press(); pressed.IsError {
		t.Errorf("press_gesture after listening: %s", pressed.Text)
	}
}
