// screenreader-mcp domain -- UpdateCheck: whether a newer server or bridge has been published.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: controller for the update check: fetch the feed once, keep the answer, and turn it into updates on request.
// BUILT BY: wiring/wiring.go, unless the check is turned off, and cmd/screenreader-mcp/check_update.go.
// USED BY: domain/controllers/tools/connect_reader.go through ToolContext, and the `check-update` subcommand.
package controllers

import (
	"context"
	"strings"
	"sync"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

const ServerComponent = "server"

// BridgeComponent names a reader's bridge as its release tags do.
func BridgeComponent(reader string) string { return strings.ToLower(reader) + "-bridge" }

type UpdateCheck struct {
	feed     ports.ReleaseFeed
	server   string
	protocol int

	mu       sync.Mutex
	answered bool
	releases entities.ReleaseFeed
}

func NewUpdateCheck(feed ports.ReleaseFeed, serverVersion string, protocol int) *UpdateCheck {
	return &UpdateCheck{feed: feed, server: serverVersion, protocol: protocol}
}

// Run fetches the feed and keeps it; an error leaves the check unanswered, so it reports no updates.
func (c *UpdateCheck) Run(ctx context.Context) error {
	releases, err := c.feed.Fetch(ctx)
	if err != nil {
		return err
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	c.releases, c.answered = releases, true
	return nil
}

// Updates is empty on a nil check, before Run has answered, and when everything is current; an empty bridgeVersion
// checks only the server.
func (c *UpdateCheck) Updates(reader, bridgeVersion string) []entities.Update {
	if c == nil {
		return nil
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	if !c.answered {
		return nil
	}
	var updates []entities.Update
	if update, ok := c.releases.UpdateFor(ServerComponent, c.server, c.protocol); ok {
		updates = append(updates, update)
	}
	if reader != "" && bridgeVersion != "" {
		if update, ok := c.releases.UpdateFor(BridgeComponent(reader), bridgeVersion, c.protocol); ok {
			updates = append(updates, update)
		}
	}
	return updates
}
