// screenreader-mcp fakes -- FakeUserListener: the UserListener port double.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: test double for domain/ports/user_listener.go.
// USED BY: the listen_to_user tool controller tests.
package fakes

import (
	"sync"
	"time"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

// FakeUserListener keeps the bridge's queue and state: a read empties the queue and leaves the state idle, unless the
// person is typing.
type FakeUserListener struct {
	mu    sync.Mutex
	clock ports.Clock
	queue []ports.UserMessage
	state ports.ConversationState
	err   error
	reads []time.Time
}

var _ ports.UserListener = (*FakeUserListener)(nil)

func NewFakeUserListener() *FakeUserListener {
	return &FakeUserListener{state: ports.ConversationIdle}
}

// TimedBy stamps each read with the clock's time, for tests where the cadence is the requirement.
func (f *FakeUserListener) TimedBy(clock ports.Clock) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.clock = clock
}

func (f *FakeUserListener) Typing() {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.state = ports.ConversationTyping
}

func (f *FakeUserListener) Send(messages ...ports.UserMessage) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.queue = append(f.queue, messages...)
	f.state = ports.ConversationSent
}

// Cancel queues a cancellation and returns the state to idle, as the bridge does when the person sends nothing.
func (f *FakeUserListener) Cancel(sentAt string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.queue = append(f.queue, ports.UserMessage{Cancelled: true, SentAt: sentAt})
	f.state = ports.ConversationIdle
}

func (f *FakeUserListener) FailWith(err error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.err = err
}

func (f *FakeUserListener) Reads() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	return len(f.reads)
}

// ReadTimes holds zero times unless TimedBy was called.
func (f *FakeUserListener) ReadTimes() []time.Time {
	f.mu.Lock()
	defer f.mu.Unlock()
	return append([]time.Time(nil), f.reads...)
}

// State is what a ping would report.
func (f *FakeUserListener) State() ports.ConversationState {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.state
}

func (f *FakeUserListener) ListenToUser() (ports.Heard, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	var at time.Time
	if f.clock != nil {
		at = f.clock.Now()
	}
	f.reads = append(f.reads, at)
	if f.err != nil {
		return ports.Heard{}, f.err
	}
	heard := ports.Heard{Messages: f.queue}
	f.queue = nil
	if f.state != ports.ConversationTyping {
		f.state = ports.ConversationIdle
	}
	heard.State = f.state
	return heard, nil
}
