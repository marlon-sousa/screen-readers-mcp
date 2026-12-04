// screenreader-mcp domain -- the Asker port (the `interact.ask` feature).
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the `interact.ask` feature: putting a question to the human and collecting the answer.
// IMPLEMENTED BY: adapters/bridge/json_lines_client.go.
// USED BY: the ask_user and wait_for_user_reply tool controllers.
// HANDED OUT BY: the handshake, only when the reader listed `interact.ask`.
package ports

import "time"

type Asker interface {
	AskUser(prompt string) (string, error)
	WaitForUserReply(ticket string, timeout time.Duration) (UserReply, error)
}

// UserReply.Text is what the person sent, and empty when they acknowledged without words or the poll went unanswered.
type UserReply struct {
	Answered bool
	Text     string
}
