// screenreader-mcp testsupport -- FakeBridge: a bridge speaking real wire frames.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: test scaffolding: a whole fake bridge serving the real JSON-lines contract over an in-memory net.Pipe.
// USED BY: the headless integration tier, server/tests/.
package testsupport

import (
	"bufio"
	"encoding/json"
	"errors"
	"io"
	"net"
	"sync"
	"time"

	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
)

type BridgeOptions struct {
	// Zero value announces a generic reader.
	Reader wire.ReaderInfo

	// Nil lists every feature; an empty non-nil slice lists none.
	Features []wire.Feature

	// Zero value describes a generic Windows machine.
	Machine wire.MachineInfo

	// Zero means this server's own version.
	ProtocolVersion int

	Synth   string
	LogPath string

	// Nil announces no field, as an older bridge does; the server must report "did not say", not "uncapped".
	SilenceCap *wire.SilenceCapInfo

	// Nil declares no field, as an older bridge does, so the server infers attendance from SilenceCap.
	Attended *bool

	// Nil says nothing, like an older bridge.
	Suppressing *bool

	// Answers `hello` without the guidance document, as an older bridge does, so the `getGuidance` fallback runs.
	OmitHandshakeGuidance bool

	// IgnoresControl makes the bridge answer a hello as one that predates the control field does: it never echoes it.
	IgnoresControl bool

	// Sent for `hello` before its answer, as a bridge asking its person does; nil sends none.
	HelloPending *wire.Pending

	// Answers `hello` with this refusal instead of a session; nil establishes one.
	HelloRefusal *Refusal
}

type FakeBridge struct {
	opts BridgeOptions

	mu       sync.Mutex
	handlers map[wire.Command]func(params json.RawMessage) (any, error)
	// conversation nil answers a ping without the field, as a bridge without `interact.listen` does.
	conversation *wire.ConversationState
	received     []wire.Command
	byeSeen      bool
	persona      string
	control      wire.ControlMode
	conn         net.Conn
}

func EveryWireFeature() []wire.Feature {
	return []wire.Feature{
		wire.FeatureInputKeys, wire.FeatureInputText,
		wire.FeatureInteractAnnounce, wire.FeatureInteractAsk, wire.FeatureInteractListen,
		wire.FeatureQuerySpeech, wire.FeatureQueryBraille, wire.FeatureQueryFocus,
		wire.FeatureQueryState, wire.FeatureQueryConfig, wire.FeatureQueryLog,
		wire.FeatureQueryPage, wire.FeatureQueryGuidance,
		wire.FeatureControlScreenReaderState, wire.FeatureControlScreenReaderConfig,
		wire.FeatureControlScreenReaderLogLevel,
	}
}

// Refusal is a handler error that the bridge answers with an error code as well as its message.
type Refusal struct {
	Code    wire.ErrorCode
	Message string
	// Data is sent as the error's details; nil sends none.
	Data map[string]string
}

func (r *Refusal) Error() string { return r.Message }

// DefaultGuidanceText is unlike anything the server writes, so it could only have come from the bridge.
const DefaultGuidanceText = "# fakereader's own guidance\n\nPress the fake key to do the fake thing.\n"

func NewFakeBridge(opts BridgeOptions) *FakeBridge {
	if opts.Reader.Name == "" {
		opts.Reader = wire.ReaderInfo{Name: "fakereader", Version: "1.0"}
	}
	if opts.Features == nil {
		opts.Features = EveryWireFeature()
	}
	if opts.Machine.Platform == "" {
		opts.Machine = wire.MachineInfo{
			Platform:        wire.PlatformWindows,
			PlatformVersion: "Windows 11 24H2",
			Language:        "en_US",
			KeyboardLayout:  "US",
		}
	}
	if opts.ProtocolVersion == 0 {
		opts.ProtocolVersion = wire.ProtocolVersion
	}
	if opts.Synth == "" {
		opts.Synth = "fakesynth"
	}
	if opts.LogPath == "" {
		opts.LogPath = `C:\logs\session.log`
	}
	return &FakeBridge{opts: opts, handlers: map[wire.Command]func(json.RawMessage) (any, error){}}
}

// An error becomes an error response, which an established session survives.
func (b *FakeBridge) Handle(cmd wire.Command, fn func(params json.RawMessage) (any, error)) {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.handlers[cmd] = fn
}

// SetConversation is what every later ping reports.
func (b *FakeBridge) SetConversation(state wire.ConversationState) {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.conversation = &state
}

func (b *FakeBridge) Received() []wire.Command {
	b.mu.Lock()
	defer b.mu.Unlock()
	return append([]wire.Command(nil), b.received...)
}

func (b *FakeBridge) SawBye() bool {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.byeSeen
}

func (b *FakeBridge) Connect() adapterports.Transport {
	client, server := net.Pipe()
	go b.serve(server)
	return &connTransport{conn: client}
}

func (b *FakeBridge) Serve(conn net.Conn) { b.serve(conn) }

// DropConnection closes the connection without a `bye`, as a crashed reader does. Safe to call from inside a handler.
func (b *FakeBridge) DropConnection() {
	b.mu.Lock()
	conn := b.conn
	b.mu.Unlock()
	if conn != nil {
		_ = conn.Close()
	}
}

func (b *FakeBridge) serve(conn net.Conn) {
	defer conn.Close()
	b.mu.Lock()
	b.conn = conn
	b.mu.Unlock()
	lines := bufio.NewScanner(conn)
	for lines.Scan() {
		var request wire.Request
		if err := json.Unmarshal(lines.Bytes(), &request); err != nil {
			return // a malformed line is a protocol fault; drop the session
		}
		command := wire.Command(request.Cmd)

		b.mu.Lock()
		b.received = append(b.received, command)
		handler, hasHandler := b.handlers[command]
		conversation := b.conversation
		if command == wire.CommandBye {
			b.byeSeen = true
		}
		b.mu.Unlock()

		var (
			result any
			err    error
		)
		switch {
		case command == wire.CommandHello:
			b.recordPersona(request.Params)
			b.recordControl(request.Params)
			if b.opts.HelloPending != nil && b.pending(conn, request.ID) != nil {
				return
			}
			if b.opts.HelloRefusal != nil {
				err = b.opts.HelloRefusal
			} else {
				result = b.helloResult()
			}
		case command == wire.CommandPing:
			ok := true
			result = wire.PingResult{OK: &ok, Suppressing: b.opts.Suppressing, Conversation: conversation}
		case command == wire.CommandBye:
			ok := true
			result = wire.AckResult{OK: &ok}
		case command == wire.CommandGetGuidance && !hasHandler:
			result = wire.GetGuidanceResult{
				Persona:    b.lastPersona(),
				Recognised: true,
				Text:       DefaultGuidanceText,
			}
		case hasHandler:
			result, err = handler(request.Params)
		default:
			// An unknown command is an error response, not a framing fault; the session continues.
			err = errors.New("unknown command " + request.Cmd)
		}

		if writeErr := b.respond(conn, request.ID, result, err); writeErr != nil {
			return
		}
		if command == wire.CommandBye {
			return
		}
	}
}

func (b *FakeBridge) Persona() string { return b.lastPersona() }

func (b *FakeBridge) lastPersona() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.persona
}

func (b *FakeBridge) recordPersona(params json.RawMessage) {
	var hello wire.HelloParams
	if err := json.Unmarshal(params, &hello); err != nil || hello.Persona == nil {
		return
	}
	b.mu.Lock()
	defer b.mu.Unlock()
	b.persona = *hello.Persona
}

func (b *FakeBridge) recordControl(params json.RawMessage) {
	var hello wire.HelloParams
	if err := json.Unmarshal(params, &hello); err != nil || hello.Control == nil {
		return
	}
	b.mu.Lock()
	defer b.mu.Unlock()
	b.control = *hello.Control
}

func (b *FakeBridge) lastControl() *wire.ControlMode {
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.opts.IgnoresControl || b.control == "" {
		return nil
	}
	control := b.control
	return &control
}

func (b *FakeBridge) helloResult() wire.HelloResult {
	result := wire.HelloResult{
		ProtocolVersion: b.opts.ProtocolVersion,
		Reader:          b.opts.Reader,
		Machine:         b.opts.Machine,
		Features:        b.opts.Features,
		Mode:            wire.CaptureModeSilent,
		Synth:           b.opts.Synth,
		LogPath:         b.opts.LogPath,
		SilenceCap:      b.opts.SilenceCap,
		Attended:        b.opts.Attended,
		Control:         b.lastControl(),
	}
	if !b.opts.OmitHandshakeGuidance && b.announces(wire.FeatureQueryGuidance) {
		result.Guidance = b.guidanceDocument()
	}
	return result
}

// The handshake copy and `getGuidance` both come from here, as in the real bridge, so the two cannot disagree.
func (b *FakeBridge) guidanceDocument() *wire.GetGuidanceResult {
	if handler := b.handlerFor(wire.CommandGetGuidance); handler != nil {
		scripted, err := handler(nil)
		if err != nil {
			return nil
		}
		if document, ok := scripted.(wire.GetGuidanceResult); ok {
			return &document
		}
		return nil
	}
	return &wire.GetGuidanceResult{
		Persona:    b.lastPersona(),
		Recognised: true,
		Text:       DefaultGuidanceText,
	}
}

func (b *FakeBridge) handlerFor(command wire.Command) func(json.RawMessage) (any, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.handlers[command]
}

func (b *FakeBridge) announces(feature wire.Feature) bool {
	for _, listed := range b.opts.Features {
		if listed == feature {
			return true
		}
	}
	return false
}

func (b *FakeBridge) pending(conn net.Conn, id int) error {
	line, err := json.Marshal(wire.Response{ID: id, Pending: b.opts.HelloPending})
	if err != nil {
		return err
	}
	_, err = conn.Write(append(line, '\n'))
	return err
}

func (b *FakeBridge) respond(conn net.Conn, id int, result any, failure error) error {
	response := wire.Response{ID: id}
	if failure != nil {
		response.Error = &wire.ErrorInfo{Message: failure.Error()}
		var refusal *Refusal
		if errors.As(failure, &refusal) {
			response.Error.Code = &refusal.Code
			response.Error.Data = refusal.Data
		}
	} else if result != nil {
		encoded, err := json.Marshal(result)
		if err != nil {
			return err
		}
		response.Result = encoded
	}
	line, err := json.Marshal(response)
	if err != nil {
		return err
	}
	_, err = conn.Write(append(line, '\n'))
	return err
}

// connTransport applies the seam's poll deadline exactly as the production leaves do.
type connTransport struct {
	conn net.Conn
}

func (t *connTransport) Read(p []byte) (int, error) {
	if err := t.conn.SetReadDeadline(time.Now().Add(adapterports.PollInterval)); err != nil {
		return 0, err
	}
	n, err := t.conn.Read(p)
	if err != nil && errors.Is(err, io.ErrClosedPipe) {
		return n, io.EOF
	}
	return n, err
}

func (t *connTransport) Write(p []byte) (int, error) { return t.conn.Write(p) }

func (t *connTransport) Close() error { return t.conn.Close() }
