// screenreader-mcp domain -- the ReleaseFeed port.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: domain port, the published releases of every component.
// IMPLEMENTED BY: adapters/releases/feed.go, and fakes/release_feed.go in tests.
// USED BY: domain/controllers/update_check.go.
package ports

import (
	"context"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

type ReleaseFeed interface {
	Fetch(ctx context.Context) (entities.ReleaseFeed, error)
}
