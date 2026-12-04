// screenreader-mcp domain -- the listen_to_user tool's tests.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package tools_test

import (
	"errors"
	"fmt"
	"testing"
	"time"

	"github.com/google/go-cmp/cmp"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers/tools"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

type heardResult struct {
	State    string `json:"state"`
	Messages []struct {
		Text      string `json:"text"`
		Cancelled bool   `json:"cancelled"`
		SentAt    string `json:"sentAt"`
		ReplyTo   string `json:"replyTo"`
		FocusNote string `json:"focusNote"`
	} `json:"messages"`
}

// listenCall wires the ping the tool polls to the same fake queue it reads, as one bridge would.
func listenCall(t *testing.T) (*testsupport.ToolCall, *testsupport.Connection) {
	t.Helper()
	built := testsupport.NewConnection("nvda", entities.FeatureInteractListen)
	call := testsupport.NewToolCall(&tools.ListenToUser{}).WithConnection(built.Connection)
	call.Control.ReportConversation(built.Listener.State)
	built.Listener.TimedBy(call.Clock)
	return call, built
}

// at runs each action once, the first time the clock has reached its offset from now.
func at(call *testsupport.ToolCall, actions map[time.Duration]func()) {
	start := call.Clock.Now()
	done := map[time.Duration]bool{}
	call.Clock.OnSleep(func(time.Duration) {
		for offset, action := range actions {
			if !done[offset] && !call.Clock.Now().Before(start.Add(offset)) {
				done[offset] = true
				action()
			}
		}
	})
}

func elapsed(call *testsupport.ToolCall, start time.Time) time.Duration {
	return call.Clock.Now().Sub(start)
}

func offsets(start time.Time, times []time.Time) []time.Duration {
	out := make([]time.Duration, len(times))
	for i, moment := range times {
		out[i] = moment.Sub(start)
	}
	return out
}

func TestListenToUserReturnsWaitingMessagesAtOnce(t *testing.T) {
	call, built := listenCall(t)
	built.Listener.Send(ports.UserMessage{Text: "Stop what you're doing", SentAt: "12:00:01.000"})

	result, err := call.Run(`{"timeout":60}`)
	if err != nil {
		t.Fatalf("listen_to_user: %v", err)
	}
	var heard heardResult
	decode(t, result, &heard)

	if len(heard.Messages) != 1 || heard.Messages[0].Text != "Stop what you're doing" {
		t.Errorf("messages = %+v, want the one waiting", heard.Messages)
	}
	if heard.State != "idle" {
		t.Errorf("state = %q, want idle once the queue was read", heard.State)
	}
	if slept := call.Clock.Slept(); len(slept) != 0 {
		t.Errorf("slept %v with a message already waiting, want no wait at all", slept)
	}
	if call.Control.Verifies() != 0 {
		t.Errorf("pinged %d times with a message already waiting, want none", call.Control.Verifies())
	}
}

func TestListenToUserWaitsThroughTypingUntilAMessageIsSent(t *testing.T) {
	call, built := listenCall(t)
	start := call.Clock.Now()
	at(call, map[time.Duration]func(){
		3 * time.Second: built.Listener.Typing,
		8 * time.Second: func() {
			built.Listener.Send(ports.UserMessage{Text: "Yes", SentAt: "12:00:08.000", ReplyTo: "ticket-1"})
		},
	})

	result, err := call.Run(`{"timeout":60}`)
	if err != nil {
		t.Fatalf("listen_to_user: %v", err)
	}
	var heard heardResult
	decode(t, result, &heard)

	if len(heard.Messages) != 1 || heard.Messages[0].Text != "Yes" || heard.Messages[0].ReplyTo != "ticket-1" {
		t.Errorf("messages = %+v, want the reply sent at 8 s", heard.Messages)
	}
	if waited := elapsed(call, start); waited != 8*time.Second {
		t.Errorf("returned after %v, want the poll that first saw `sent`, at 8 s", waited)
	}
	if reads := offsets(start, built.Listener.ReadTimes()); !cmp.Equal(reads, []time.Duration{0, 8 * time.Second}) {
		t.Errorf("read at %v, want once at the start and once when the ping said sent", reads)
	}
}

func TestListenToUserPollsByPingEveryHalfSecond(t *testing.T) {
	call, built := listenCall(t)

	if _, err := call.Run(`{"timeout":5}`); err != nil {
		t.Fatalf("listen_to_user: %v", err)
	}

	slept := call.Clock.Slept()
	if len(slept) != 10 {
		t.Fatalf("slept %v, want ten half-second polls in five seconds", slept)
	}
	for _, step := range slept {
		if step != 500*time.Millisecond {
			t.Fatalf("slept %v, want every step to be 0.5 s", slept)
		}
	}
	if call.Control.Verifies() != 10 {
		t.Errorf("pinged %d times, want once per poll", call.Control.Verifies())
	}
	if built.Listener.Reads() != 2 {
		t.Errorf("read %d times, want once at the start and once at the timeout for the final state",
			built.Listener.Reads())
	}
}

func TestListenToUserReadsEveryThirtySecondsSoTheSessionIsNotAbandoned(t *testing.T) {
	call, built := listenCall(t)
	start := call.Clock.Now()

	if _, err := call.Run(`{"timeout":95}`); err != nil {
		t.Fatalf("listen_to_user: %v", err)
	}

	want := []time.Duration{0, 30 * time.Second, 60 * time.Second, 90 * time.Second, 95 * time.Second}
	if reads := offsets(start, built.Listener.ReadTimes()); !cmp.Equal(reads, want) {
		t.Errorf("read at %v, want %v: a read resets the bridge's inactivity watchdog and a ping does not",
			reads, want)
	}
}

func TestListenToUserReadsAsSoonAsTheUserCancels(t *testing.T) {
	call, built := listenCall(t)
	start := call.Clock.Now()
	at(call, map[time.Duration]func(){
		2 * time.Second: built.Listener.Typing,
		5 * time.Second: func() { built.Listener.Cancel("12:00:05.000") },
	})

	result, err := call.Run(`{"timeout":60}`)
	if err != nil {
		t.Fatalf("listen_to_user: %v", err)
	}
	var heard heardResult
	decode(t, result, &heard)

	if len(heard.Messages) != 1 || !heard.Messages[0].Cancelled || heard.Messages[0].Text != "" {
		t.Errorf("messages = %+v, want one cancellation with no text", heard.Messages)
	}
	if waited := elapsed(call, start); waited != 5*time.Second {
		t.Errorf("returned after %v, want 5 s: a cancellation leaves the state idle, so leaving typing must "+
			"trigger the read rather than the next 30 s keep-alive", waited)
	}
}

func TestListenToUserTimesOutWithTheStateAsItIs(t *testing.T) {
	call, built := listenCall(t)
	at(call, map[time.Duration]func(){time.Second: built.Listener.Typing})

	result, err := call.Run(`{"timeout":10}`)
	if err != nil {
		t.Fatalf("a timeout with nothing sent is an answer, not an error: %v", err)
	}
	var heard heardResult
	decode(t, result, &heard)

	if len(heard.Messages) != 0 {
		t.Errorf("messages = %+v, want none", heard.Messages)
	}
	if heard.State != "typing" {
		t.Errorf("state = %q, want typing, so the agent knows to listen again", heard.State)
	}
	if heard.Messages == nil {
		t.Error("messages is null; it is required, so an empty read must marshal as []")
	}
}

func TestListenToUserTimeouts(t *testing.T) {
	cases := []struct {
		params string
		want   time.Duration
	}{
		{``, 60 * time.Second},
		{`{}`, 60 * time.Second},
		{`{"timeout":12.5}`, 12500 * time.Millisecond},
		{`{"timeout":7200}`, 3600 * time.Second},
		{`{"timeout":0}`, 0},
	}
	for _, c := range cases {
		t.Run(fmt.Sprintf("%q", c.params), func(t *testing.T) {
			call, _ := listenCall(t)
			start := call.Clock.Now()

			if _, err := call.Run(c.params); err != nil {
				t.Fatalf("listen_to_user: %v", err)
			}
			if waited := elapsed(call, start); waited != c.want {
				t.Errorf("waited %v, want %v", waited, c.want)
			}
		})
	}
}

func TestListenToUserFromABridgeThatReportsNoConversationStillHearsAtTheKeepAlive(t *testing.T) {
	call, built := listenCall(t)
	call.Control.ReportConversation(nil)
	start := call.Clock.Now()
	at(call, map[time.Duration]func(){
		10 * time.Second: func() { built.Listener.Send(ports.UserMessage{Text: "Wait", SentAt: "12:00:10.000"}) },
	})

	result, err := call.Run(`{"timeout":60}`)
	if err != nil {
		t.Fatalf("listen_to_user: %v", err)
	}
	var heard heardResult
	decode(t, result, &heard)

	if len(heard.Messages) != 1 {
		t.Errorf("messages = %+v, want the one sent at 10 s", heard.Messages)
	}
	if waited := elapsed(call, start); waited != 30*time.Second {
		t.Errorf("returned after %v, want the 30 s read", waited)
	}
}

func TestListenToUserIsRefusedWhenTheReaderDidNotAnnounceConverse(t *testing.T) {
	built := testsupport.NewConnection("nvda", entities.FeatureInteractAnnounce, entities.FeatureInteractAsk)
	call := testsupport.NewToolCall(&tools.ListenToUser{}).WithConnection(built.Connection)

	_, err := call.Run(``)

	var feature *tools.FeatureError
	if !asFeatureError(err, &feature) {
		t.Fatalf("listen_to_user = %v, want a *FeatureError", err)
	}
	if feature.Feature != entities.FeatureInteractListen {
		t.Errorf("Feature = %q, want converse", feature.Feature)
	}
}

func TestListenToUserSurfacesABridgeFailure(t *testing.T) {
	call, built := listenCall(t)
	built.Listener.FailWith(errors.New("bridge refused listenToUser: something broke"))

	if _, err := call.Run(``); err == nil {
		t.Fatal("a failed read was reported as success")
	}
}

func TestListenToUserEndsOnALostConnection(t *testing.T) {
	call, _ := listenCall(t)
	at(call, map[time.Duration]func(){
		2 * time.Second: func() { call.Control.FailVerifyWith(ports.ErrConnectionLost) },
	})

	_, err := call.Run(`{"timeout":60}`)

	if !errors.Is(err, ports.ErrConnectionLost) {
		t.Errorf("listen_to_user = %v, want the loss", err)
	}
}

func TestListenToUserStopsWithoutReadingWhenTheClientCancels(t *testing.T) {
	call, built := listenCall(t)
	cancelled := make(chan struct{})
	call.Context.Done = cancelled
	at(call, map[time.Duration]func(){
		2 * time.Second: func() {
			close(cancelled)
			built.Listener.Send(ports.UserMessage{Text: "nobody will hear this", SentAt: "12:00:02.000"})
		},
	})

	if _, err := call.Run(`{"timeout":60}`); err == nil {
		t.Fatal("an abandoned listen returned success")
	}
	if built.Listener.Reads() != 1 {
		t.Errorf("read %d times, want only the first: a read after the client left consumes a message "+
			"nobody receives", built.Listener.Reads())
	}
}

func TestListenToUserStopsWhenTheSessionEnds(t *testing.T) {
	call, built := listenCall(t)
	at(call, map[time.Duration]func(){
		2 * time.Second: func() { _ = call.Control.Disconnect() },
	})

	if _, err := call.Run(`{"timeout":60}`); err == nil {
		t.Fatal("a listen whose session ended returned success")
	}
	if built.Listener.Reads() != 1 {
		t.Errorf("read %d times, want only the first", built.Listener.Reads())
	}
}
