// screenreader-mcp domain -- the listen_to_user tool.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: controller, gated on converse: waits for the person at the reader to send something, without the bridge holding a
// request.
// USES: ports.UserListener through ToolContext.Listener(), ConnectionControl.Verify for the fast poll, and ports.Clock.
// LISTED BY: registry.go.
package tools

import (
	"encoding/json"
	"errors"
	"time"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

const (
	defaultListenTimeout = 60 * time.Second
	maxListenTimeout     = 3600 * time.Second
	listenPollInterval   = 500 * time.Millisecond

	// listenKeepAlive must stay under the bridge's 120 s inactivity watchdog, which listenToUser resets and ping does not.
	listenKeepAlive = 30 * time.Second
)

var (
	errListenSessionEnded = errors.New(
		"the session ended while listen_to_user was waiting; nothing the user sent was read")
	errListenAbandoned = errors.New("listen_to_user was cancelled by the client; nothing the user sent was read")
)

type ListenToUser struct{}

var _ Tool = (*ListenToUser)(nil)

func (t *ListenToUser) Name() string { return "listen_to_user" }

func (t *ListenToUser) Capability() entities.Capability { return entities.CapabilityConverse }

func (t *ListenToUser) Description() string {
	return "Read what the human at the reader has sent you, unasked. They can stop you at any " +
		"moment and open a message dialog; from that instant every other call on the reader is " +
		"refused -- 'the user is typing' while the dialog is open, 'first, listen' once they " +
		"have sent -- until you call this. Messages already waiting are returned at once. " +
		"Otherwise it WAITS, through the person typing, until a message arrives or `timeout` " +
		"passes, and then returns what is there with the conversation `state`. An empty " +
		"`messages` at the timeout is a normal answer, not a failure; `state: typing` then " +
		"means they are still writing, so call again. A message with `cancelled: true` means " +
		"they opened the dialog and sent nothing. A `focusNote` means focus did not return " +
		"to where it was after the dialog -- a menu may have closed or an edit committed -- " +
		"so check the application again before you blame it. TO STAY REACHABLE WHILE YOU " +
		"WORK, keep one call waiting with a long timeout: in a client that moves a long tool " +
		"call to the background (Claude Code does, after the threshold its user sets in " +
		"CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS), it returns the moment the human presses Send, " +
		"even mid-task; handle the message, then start another. In a client that blocks on " +
		"a long call, use a short timeout instead. Waiting keeps the session alive, so a " +
		"long listen does not end it for inactivity."
}

func (t *ListenToUser) InputSchema() json.RawMessage {
	return json.RawMessage(`{
		"type": "object",
		"properties": {
			"timeout": {
				"type": "number",
				"minimum": 0,
				"maximum": 3600,
				"description": "How long to wait for a message when none is waiting, in seconds. Default 60, maximum 3600 for a background listen. 0 reads what is waiting and does not wait at all."
			}
		},
		"additionalProperties": false
	}`)
}

func (t *ListenToUser) OutputSchema() json.RawMessage {
	return json.RawMessage(`{
	"type": "object",
	"properties": {
		"state": {
			"type": "string",
			"enum": ["idle", "typing", "sent"],
			"description": "The conversation after this read: idle when nothing is pending and every tool works, typing when the human has the message dialog open, sent when a message arrived after this read and is waiting for the next one."
		},
		"messages": {
			"type": "array",
			"description": "Every message the human sent that you had not read, oldest first. Each is now read, and will not be returned again. Empty when nothing arrived before the timeout.",
			"items": {
				"type": "object",
				"properties": {
					"text": {"type": "string", "description": "What the human sent. Empty for a cancellation."},
					"cancelled": {"type": "boolean", "description": "True when the human opened the dialog and sent nothing."},
					"sentAt": {"type": "string", "description": "When it was sent, on the same clock as a speech entry's emittedAt, so it can be placed among what the reader said."},
					"replyTo": {"type": "string", "description": "The ask_user ticket this message answered. Absent when it answered none."},
					"focusNote": {"type": "string", "description": "Where focus was before the dialog and where it is now. Absent when focus returned to where it was."}
				},
				"required": ["text", "cancelled", "sentAt"]
			}
		}
	},
	"required": ["state", "messages"]
}`)
}

type listenToUserParams struct {
	// Timeout nil means the default; 0 means do not wait.
	Timeout *float64 `json:"timeout,omitempty"`
}

type userMessageResult struct {
	Text      string `json:"text"`
	Cancelled bool   `json:"cancelled"`
	SentAt    string `json:"sentAt"`
	ReplyTo   string `json:"replyTo,omitempty"`
	FocusNote string `json:"focusNote,omitempty"`
}

type listenToUserResult struct {
	State    string              `json:"state"`
	Messages []userMessageResult `json:"messages"`
}

func (t *ListenToUser) Execute(ctx ToolContext, params json.RawMessage) (any, error) {
	listener, err := ctx.Listener()
	if err != nil {
		return nil, err
	}
	var request listenToUserParams
	if err := decodeParams(params, &request); err != nil {
		return nil, err
	}

	heard, err := t.wait(ctx, listener, listenTimeout(request.Timeout))
	if err != nil {
		return nil, err
	}
	return listened(heard), nil
}

func listenTimeout(requested *float64) time.Duration {
	if requested == nil {
		return defaultListenTimeout
	}
	timeout := time.Duration(*requested * float64(time.Second))
	return max(0, min(timeout, maxListenTimeout))
}

// wait reads at once, then polls by ping and reads only when the ping says a message is there or the person stopped
// typing; a read every listenKeepAlive keeps the session from expiring while nobody acts.
func (t *ListenToUser) wait(ctx ToolContext, listener ports.UserListener, timeout time.Duration) (ports.Heard, error) {
	heard, err := listener.ListenToUser()
	if err != nil {
		return ports.Heard{}, err
	}
	lastRead := ctx.Clock.Now()
	deadline := lastRead.Add(timeout)
	previous := heard.State

	for len(heard.Messages) == 0 {
		remaining := deadline.Sub(ctx.Clock.Now())
		if remaining <= 0 {
			break
		}
		ctx.Clock.Sleep(min(listenPollInterval, remaining))
		if err := stillWanted(ctx); err != nil {
			return ports.Heard{}, err
		}

		if ctx.Clock.Now().Sub(lastRead) < listenKeepAlive {
			report, err := ctx.Control.Verify()
			if err != nil {
				return ports.Heard{}, err
			}
			current := report.Conversation
			stoppedTyping := previous == ports.ConversationTyping && current != ports.ConversationTyping
			if current != "" {
				previous = current
			}
			if current != ports.ConversationSent && !stoppedTyping {
				continue
			}
		}

		heard, err = listener.ListenToUser()
		if err != nil {
			return ports.Heard{}, err
		}
		lastRead = ctx.Clock.Now()
		previous = heard.State
	}

	if len(heard.Messages) == 0 && ctx.Clock.Now().After(lastRead) {
		if err := stillWanted(ctx); err != nil {
			return ports.Heard{}, err
		}
		return listener.ListenToUser()
	}
	return heard, nil
}

// stillWanted must be checked before every read, because a read marks the messages it returns as read.
func stillWanted(ctx ToolContext) error {
	select {
	case <-ctx.Done:
		return errListenAbandoned
	default:
	}
	if ctx.Control.Current() != ctx.Connection {
		return errListenSessionEnded
	}
	return nil
}

func listened(heard ports.Heard) listenToUserResult {
	messages := make([]userMessageResult, 0, len(heard.Messages))
	for _, m := range heard.Messages {
		messages = append(messages, userMessageResult{
			Text:      m.Text,
			Cancelled: m.Cancelled,
			SentAt:    m.SentAt,
			ReplyTo:   m.ReplyTo,
			FocusNote: m.FocusNote,
		})
	}
	return listenToUserResult{State: string(heard.State), Messages: messages}
}
