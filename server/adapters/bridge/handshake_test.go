// screenreader-mcp adapters -- tests for handshake.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package bridge_test

import (
	"errors"
	"io"
	"strings"
	"testing"

	"github.com/google/go-cmp/cmp"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/bridge"
	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

// answeredBy scripts which endpoints have something listening: an endpoint in
// the map is served by that bridge, and any other endpoint refuses the dial.
func answeredBy(bridges map[string]*testsupport.FakeBridge) bridge.DialerFactory {
	return func(endpoint entities.Endpoint) (adapterports.Dialer, error) {
		fake, ok := bridges[endpoint.String()]
		if !ok {
			return nil, errors.New("connection refused")
		}
		return func() (adapterports.Transport, error) { return fake.Connect(), nil }, nil
	}
}

func newHandshake(t testing.TB, bridges map[string]*testsupport.FakeBridge) *bridge.Handshake {
	t.Helper()
	return bridge.NewHandshake(answeredBy(bridges), fakes.NewFakeClock(), fakes.NewFakeLog())
}

func silent() ports.SessionOptions {
	return ports.SessionOptions{Mode: entities.CaptureSilent}
}

func TestDialEstablishesASessionFromHello(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Reader:  wire.ReaderInfo{Name: "nvda", Version: "2026.1"},
		Synth:   "espeak",
		LogPath: `C:\logs\session.log`,
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:nvdaMcpBridge": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	want := entities.ReaderIdentity{Name: "nvda", Version: "2026.1"}
	if diff := cmp.Diff(want, connection.Session.Reader); diff != "" {
		t.Errorf("reader identity (-want +got):\n%s", diff)
	}
	if connection.Session.Synth != "espeak" {
		t.Errorf("synth = %q, want the reader's own", connection.Session.Synth)
	}
	if got := fake.Received(); len(got) == 0 || got[0] != wire.CommandHello {
		t.Errorf("first command = %v, want hello to be sent first", got)
	}
}

func TestDialHandsOverOnlyTheListedFeatures(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Features: []wire.Feature{wire.FeatureQuerySpeech, wire.FeatureInputKeys, wire.FeatureInputText},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:reader": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "reader", "local:reader"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	if connection.Speech == nil {
		t.Error("speech was announced but no SpeechReader was handed over")
	}
	if connection.Gestures == nil {
		t.Error("gestures were announced but no GestureSender was handed over")
	}
	if connection.Text == nil {
		t.Error("typing was announced but no TextTyper was handed over")
	}
	if connection.Braille != nil {
		t.Error("braille was NOT announced but a BrailleReader was handed over")
	}
	if connection.ConfigRead != nil || connection.ConfigWrite != nil {
		t.Error("no config feature was listed but a config port was handed over")
	}
	if connection.Announcer != nil || connection.Asker != nil {
		t.Error("no interact feature was listed but an interact port was handed over")
	}
	if connection.Listener != nil {
		t.Error("converse was NOT announced but a UserListener was handed over")
	}
	if connection.Lifecycle == nil {
		t.Error("the lifecycle belongs to no feature and must always be present")
	}
}

func TestDialHandsOverOnlyTheHalfOfASplitFeatureThatWasListed(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Features: []wire.Feature{wire.FeatureQueryConfig, wire.FeatureInteractAnnounce, wire.FeatureQueryLog},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:reader": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "reader", "local:reader"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	if connection.ConfigRead == nil || connection.ConfigWrite != nil {
		t.Error("query.config alone must hand over the inspector and not the setter")
	}
	if connection.Announcer == nil || connection.Asker != nil {
		t.Error("interact.announce alone must hand over the announcer and not the asker")
	}
	if connection.ReaderLog == nil || connection.LogLevel != nil {
		t.Error("query.log alone must hand over the log reader and not the level setter")
	}
}

func TestDialCopiesTheMachineTheBridgeDescribed(t *testing.T) {
	machine := wire.MachineInfo{
		Platform: wire.PlatformWindows, PlatformVersion: "Windows 11 24H2 (10.0.26100.1)",
		Language: "pt_BR", KeyboardLayout: "Portuguese (Brazil ABNT2)",
	}
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{Machine: machine})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:reader": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "reader", "local:reader"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	want := entities.Machine{
		Platform: "windows", PlatformVersion: "Windows 11 24H2 (10.0.26100.1)",
		Language: "pt_BR", KeyboardLayout: "Portuguese (Brazil ABNT2)",
	}
	if connection.Session.Machine != want {
		t.Errorf("machine = %+v, want %+v", connection.Session.Machine, want)
	}
}

func TestAPlatformThisServerDoesNotKnowIsKeptAsSent(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Machine: wire.MachineInfo{Platform: "android"},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:reader": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "reader", "local:reader"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}
	if connection.Session.Machine.Platform != "android" {
		t.Errorf("platform = %q, want the bridge's own word kept", connection.Session.Machine.Platform)
	}
}

func TestDialHandsOverAListenerWhenConverseIsAnnounced(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Features: []wire.Feature{wire.FeatureInteractListen},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:reader": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "reader", "local:reader"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}
	if connection.Listener == nil {
		t.Error("converse was announced but no UserListener was handed over")
	}
}

func TestDialFallsThroughToTheNextEndpointInDeclaredOrder(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"tls:127.0.0.1:8765": fake})

	reader := testsupport.Reader(t, "nvda", "local:nvdaMcpBridge", "tls:127.0.0.1:8765")
	connection, err := handshake.Dial(reader, silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	if connection.Endpoint.String() != "tls:127.0.0.1:8765" {
		t.Errorf("answered by %s, want the second declared endpoint", connection.Endpoint)
	}
}

func TestDialReportsEveryEndpointThatFailed(t *testing.T) {
	handshake := newHandshake(t, nil)

	reader := testsupport.Reader(t, "nvda", "local:nvdaMcpBridge", "tls:127.0.0.1:8765")
	_, err := handshake.Dial(reader, silent())

	if err == nil {
		t.Fatal("Dial succeeded with nothing listening")
	}
	for _, endpoint := range []string{"local:nvdaMcpBridge", "tls:127.0.0.1:8765"} {
		if !strings.Contains(err.Error(), endpoint) {
			t.Errorf("error %q does not name the failed endpoint %s", err, endpoint)
		}
	}
}

func TestDialReportsAProtocolMismatchAndStopsTrying(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{ProtocolVersion: 99})
	other := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{
		"local:nvdaMcpBridge": fake,
		"tls:127.0.0.1:8765":  other,
	})

	reader := testsupport.Reader(t, "nvda", "local:nvdaMcpBridge", "tls:127.0.0.1:8765")
	_, err := handshake.Dial(reader, silent())

	var mismatch *ports.ProtocolMismatchError
	if !errors.As(err, &mismatch) {
		t.Fatalf("Dial error = %v, want a *ports.ProtocolMismatchError", err)
	}
	if mismatch.BridgeVersion != 99 {
		t.Errorf("bridge version = %d, want the one it announced", mismatch.BridgeVersion)
	}
	if diff := cmp.Diff([]int{wire.ProtocolVersion}, mismatch.ServerVersions); diff != "" {
		t.Errorf("server versions (-want +got):\n%s", diff)
	}
	if len(other.Received()) != 0 {
		t.Error("the second endpoint was dialed after a bridge answered with a bad version")
	}
}

func TestADeclinedSessionStopsTryingAndKeepsItsCode(t *testing.T) {
	declining := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		HelloRefusal: &testsupport.Refusal{
			Code:    wire.ErrorCodeDeclined,
			Message: "The person at the reader declined this session.",
			Data:    map[string]string{"by": "person"},
		},
	})
	other := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{
		"local:nvdaMcpBridge": declining,
		"tls:127.0.0.1:8765":  other,
	})

	reader := testsupport.Reader(t, "nvda", "local:nvdaMcpBridge", "tls:127.0.0.1:8765")
	_, err := handshake.Dial(reader, silent())

	var answered *bridge.BridgeError
	if !errors.As(err, &answered) {
		t.Fatalf("Dial error = %v, want a *bridge.BridgeError", err)
	}
	if answered.FailureCode() != "declined" || answered.FailureDetails()["by"] != "person" {
		t.Errorf("code %q, details %v; want declined by person", answered.FailureCode(), answered.FailureDetails())
	}
	if len(other.Received()) != 0 {
		t.Error("the second endpoint was dialed after the person declined")
	}
}

func TestAHelloAnsweredAfterAPendingFrameEstablishesTheSession(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		HelloPending: &wire.Pending{Reason: "awaitingPerson", Seconds: 60},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:nvdaMcpBridge": fake})

	reader := testsupport.Reader(t, "nvda", "local:nvdaMcpBridge")
	if _, err := handshake.Dial(reader, silent()); err != nil {
		t.Fatalf("Dial: %v", err)
	}
}

func TestDialRefusesToInventACaptureMode(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:reader": fake})

	_, err := handshake.Dial(testsupport.Reader(t, "reader", "local:reader"), ports.SessionOptions{})

	if err == nil {
		t.Fatal("Dial succeeded with no capture mode")
	}
	if len(fake.Received()) != 0 {
		t.Error("a request was sent despite the missing capture mode")
	}
}

func TestDialRejectsAReaderWithNoEndpoints(t *testing.T) {
	handshake := newHandshake(t, nil)

	_, err := handshake.Dial(entities.ConfiguredReader{Name: "nvda"}, silent())

	if err == nil {
		t.Fatal("Dial succeeded for a reader with nowhere to dial")
	}
}

func TestDialRetainsUnknownFeatures(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Features: []wire.Feature{wire.FeatureQuerySpeech, "teleportation"},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:reader": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "reader", "local:reader"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	want := []string{"query.speech", "teleportation"}
	if diff := cmp.Diff(want, connection.Session.Features.Strings()); diff != "" {
		t.Errorf("features (-want +got):\n%s", diff)
	}
}

func TestTheHandshakeCarriesTheSilenceCap(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Reader: wire.ReaderInfo{Name: "nvda", Version: "2026.1"},
		SilenceCap: &wire.SilenceCapInfo{
			Enabled: true, WarnAfterSeconds: 45, LiftAfterSeconds: 90,
		},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:nvdaMcpBridge": fake})
	connection, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	got := connection.Session.SilenceCap
	if got == nil {
		t.Fatal("the cap did not survive the handshake")
	}
	want := &entities.SilenceCap{Enabled: true, WarnAfter: 45, LiftAfter: 90}
	if diff := cmp.Diff(want, got); diff != "" {
		t.Errorf("silence cap (-want +got):\n%s", diff)
	}
}

func TestTheHandshakeCarriesDeclaredAttendance(t *testing.T) {
	present := true
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Reader: wire.ReaderInfo{Name: "nvda", Version: "2026.1"},
		SilenceCap: &wire.SilenceCapInfo{
			Enabled: false, WarnAfterSeconds: 45, LiftAfterSeconds: 90,
		},
		Attended: &present,
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:nvdaMcpBridge": fake})
	connection, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	got := connection.Session.Attended
	if got == nil {
		t.Fatal("attendance did not survive the handshake")
	}
	if !*got {
		t.Error("a declared human arrived as an empty room")
	}
	if connection.Session.SilenceCap.Enabled {
		t.Error("the cap was rewritten to agree with attendance; they are two facts")
	}
}

func TestABridgeThatDeclaresNoAttendanceLeavesItNil(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Reader: wire.ReaderInfo{Name: "nvda", Version: "2026.1"},
		SilenceCap: &wire.SilenceCapInfo{
			Enabled: true, WarnAfterSeconds: 45, LiftAfterSeconds: 90,
		},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:nvdaMcpBridge": fake})
	connection, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	if connection.Session.Attended != nil {
		t.Errorf("attended = %v, want nil for a bridge that did not declare",
			*connection.Session.Attended)
	}
}

func TestABridgeThatSendsNoCapLeavesItNil(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Reader: wire.ReaderInfo{Name: "nvda", Version: "2026.1"},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:nvdaMcpBridge": fake})
	connection, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	if connection.Session.SilenceCap != nil {
		t.Errorf("silence cap = %+v, want nil for a bridge that did not say",
			*connection.Session.SilenceCap)
	}
}

// closedThenOther serves the local endpoint with a transport that hangs up before answering `hello`, and every other
// endpoint with other.
func closedThenOther(hangUp func(*fakes.FakeTransport), other *testsupport.FakeBridge) bridge.DialerFactory {
	return func(endpoint entities.Endpoint) (adapterports.Dialer, error) {
		if endpoint.Kind == entities.TransportLocal {
			return func() (adapterports.Transport, error) {
				transport := fakes.NewFakeTransport(fakes.NewFakeClock())
				hangUp(transport)
				return transport, nil
			}, nil
		}
		return func() (adapterports.Transport, error) { return other.Connect(), nil }, nil
	}
}

func TestALocalBridgeThatClosesBeforeAnsweringHelloIsInUseAndStopsTrying(t *testing.T) {
	for name, hangUp := range map[string]func(*fakes.FakeTransport){
		"before reading hello": func(transport *fakes.FakeTransport) { _ = transport.Close() },
		"after reading hello":  func(transport *fakes.FakeTransport) { transport.QueueEOF() },
	} {
		t.Run(name, func(t *testing.T) {
			other := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
			handshake := bridge.NewHandshake(closedThenOther(hangUp, other), fakes.NewFakeClock(), fakes.NewFakeLog())

			_, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge", "tls:127.0.0.1:8765"),
				silent())

			var closed *bridge.ClosedAtOnceError
			if !errors.As(err, &closed) {
				t.Fatalf("err = %v, want the bridge reported as closing at once", err)
			}
			for _, named := range []string{`"nvda"`, "local:nvdaMcpBridge", "in use by another session"} {
				if !strings.Contains(err.Error(), named) {
					t.Errorf("error %q does not name %s", err, named)
				}
			}
			if len(other.Received()) != 0 {
				t.Error("another endpoint was dialed after a bridge closed the door")
			}
		})
	}
}

func TestATLSDoorClosedAtOnceStopsTrying(t *testing.T) {
	other := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	factory := func(endpoint entities.Endpoint) (adapterports.Dialer, error) {
		if endpoint.Kind == entities.TransportTLS {
			return func() (adapterports.Transport, error) {
				return nil, &bridge.ClosedAtOnceError{Cause: io.EOF}
			}, nil
		}
		return func() (adapterports.Transport, error) { return other.Connect(), nil }, nil
	}
	handshake := bridge.NewHandshake(factory, fakes.NewFakeClock(), fakes.NewFakeLog())

	_, err := handshake.Dial(testsupport.Reader(t, "nvda", "tls:127.0.0.1:8765", "local:nvdaMcpBridge"), silent())

	var closed *bridge.ClosedAtOnceError
	if !errors.As(err, &closed) {
		t.Fatalf("err = %v, want the bridge reported as closing at once", err)
	}
	if len(other.Received()) != 0 {
		t.Error("another endpoint was dialed after a bridge closed the door")
	}
}

func TestABridgeThatNeverAnswersHelloIsNotReportedAsInUse(t *testing.T) {
	clock := fakes.NewFakeClock()
	factory := func(entities.Endpoint) (adapterports.Dialer, error) {
		return func() (adapterports.Transport, error) { return fakes.NewFakeTransport(clock), nil }, nil
	}
	handshake := bridge.NewHandshake(factory, clock, fakes.NewFakeLog())

	_, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"), silent())

	var closed *bridge.ClosedAtOnceError
	if err == nil || errors.As(err, &closed) {
		t.Errorf("err = %v, want a timeout rather than a door closed at once", err)
	}
}

func TestAPinMismatchStopsTrying(t *testing.T) {
	other := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	factory := func(endpoint entities.Endpoint) (adapterports.Dialer, error) {
		if endpoint.Kind == entities.TransportTLS {
			return func() (adapterports.Transport, error) { return nil, &entities.PinMismatchError{} }, nil
		}
		return func() (adapterports.Transport, error) { return other.Connect(), nil }, nil
	}
	handshake := bridge.NewHandshake(factory, fakes.NewFakeClock(), fakes.NewFakeLog())

	_, err := handshake.Dial(testsupport.Reader(t, "nvda", "tls:127.0.0.1:8765", "local:nvdaMcpBridge"), silent())

	var mismatch *entities.PinMismatchError
	if !errors.As(err, &mismatch) {
		t.Fatalf("err = %v, want the pin mismatch", err)
	}
	if len(other.Received()) != 0 {
		t.Error("another endpoint was dialed after the wrong bridge answered")
	}
}

func observe() ports.SessionOptions {
	return ports.SessionOptions{Mode: entities.CaptureLive, Control: entities.ControlObserve}
}

func TestAnObserveSessionIsHandedNoPortThatMovesTheMachine(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Features: []wire.Feature{
			wire.FeatureQuerySpeech, wire.FeatureQueryConfig, wire.FeatureInteractAnnounce,
			wire.FeatureInputKeys, wire.FeatureInputText, wire.FeatureInteractAsk,
			wire.FeatureControlScreenReaderState, wire.FeatureControlScreenReaderConfig,
			wire.FeatureControlScreenReaderLogLevel,
		},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:nvdaMcpBridge": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"), observe())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	if connection.Session.Control != entities.ControlObserve {
		t.Errorf("session control = %q, want observe", connection.Session.Control)
	}
	if connection.Gestures != nil || connection.Text != nil || connection.Asker != nil ||
		connection.StateWrite != nil || connection.ConfigWrite != nil || connection.LogLevel != nil {
		t.Errorf("an observe session was handed a port that moves the machine: %+v", connection)
	}
	if connection.Speech == nil || connection.ConfigRead == nil || connection.Announcer == nil {
		t.Errorf("an observe session lost a read port: speech=%v configRead=%v announcer=%v",
			connection.Speech, connection.ConfigRead, connection.Announcer)
	}
}

func TestAFullSessionIsStillHandedItsMovingPorts(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		Features: []wire.Feature{wire.FeatureInputKeys, wire.FeatureControlScreenReaderConfig},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:nvdaMcpBridge": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"), silent())
	if err != nil {
		t.Fatalf("Dial: %v", err)
	}

	if connection.Gestures == nil || connection.ConfigWrite == nil {
		t.Errorf("a full session lost a moving port: gestures=%v configWrite=%v",
			connection.Gestures, connection.ConfigWrite)
	}
	if connection.Session.Control != entities.ControlFull {
		t.Errorf("session control = %q, want full", connection.Session.Control)
	}
}

func TestAnObserveSessionFailsClosedOnABridgeThatDoesNotEchoTheMode(t *testing.T) {
	fake := testsupport.NewFakeBridge(testsupport.BridgeOptions{
		IgnoresControl: true,
		Features:       []wire.Feature{wire.FeatureInputKeys},
	})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:nvdaMcpBridge": fake})

	connection, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"), observe())

	var notHonoured *bridge.ControlNotHonouredError
	if !errors.As(err, &notHonoured) {
		t.Fatalf("Dial = %v, %v; want a ControlNotHonouredError", connection, err)
	}
	if connection != nil {
		t.Error("a connection was returned for a session the bridge never confirmed as observe-only")
	}
}

func TestAnUnconfirmedObserveSessionDoesNotTryTheNextEndpoint(t *testing.T) {
	old := testsupport.NewFakeBridge(testsupport.BridgeOptions{IgnoresControl: true})
	other := testsupport.NewFakeBridge(testsupport.BridgeOptions{})
	handshake := newHandshake(t, map[string]*testsupport.FakeBridge{"local:old": old, "local:other": other})

	_, err := handshake.Dial(testsupport.Reader(t, "nvda", "local:old", "local:other"), observe())

	var notHonoured *bridge.ControlNotHonouredError
	if !errors.As(err, &notHonoured) {
		t.Fatalf("Dial error = %v, want a ControlNotHonouredError", err)
	}
	if got := other.Received(); len(got) != 0 {
		t.Errorf("the next endpoint was contacted: %v", got)
	}
}
