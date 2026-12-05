// screenreader-mcp adapters -- the Fetcher seam.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter seam between adapters, invisible to the domain.
// IMPLEMENTED BY: adapters/releases/http_fetcher.go, and a fake in tests.
// USED BY: adapters/releases/feed.go.
package ports

import "context"

type Fetcher interface {
	Fetch(ctx context.Context, url string) ([]byte, error)
}
