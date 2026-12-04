// screenreader-mcp domain -- the UserListener port (the `interact.listen` feature).
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the `interact.listen` feature: reading what the person at the reader sent unasked.
// IMPLEMENTED BY: adapters/bridge/json_lines_client.go.
// USED BY: the listen_to_user tool controller.
// HANDED OUT BY: the handshake, only when the reader listed `interact.listen`.
package ports

import "errors"

// ConversationState empty means the bridge did not say.
type ConversationState string

const (
	ConversationIdle   ConversationState = "idle"
	ConversationTyping ConversationState = "typing"
	ConversationSent   ConversationState = "sent"
)

// Any port's call fails with one of these, matched by errors.Is, while the person holds the floor.
var (
	ErrUserIsTyping = errors.New("the user is typing a message")
	ErrListenFirst  = errors.New("the user has sent a message that was not read")
)

// UserMessage.SentAt is on the same clock as a speech entry's EmittedAt.
type UserMessage struct {
	Text string
	// Cancelled means the person opened the message dialog and sent nothing; Text is then empty.
	Cancelled bool
	SentAt    string
	// ReplyTo is empty unless the message answered an ask_user ticket.
	ReplyTo string
	// FocusNote is empty unless focus did not return, after the dialog, to where it was.
	FocusNote string
}

// Heard.State is the conversation state after the read.
type Heard struct {
	State    ConversationState
	Messages []UserMessage
}

type UserListener interface {
	// ListenToUser never blocks on the person: it marks every message it returns as read.
	ListenToUser() (Heard, error)
}
