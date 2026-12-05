// screenreader-mcp adapters -- Feed: the site's releases.json, decoded.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter implementing domain/ports/release_feed.go over the Fetcher seam.
// BUILT BY: wiring/wiring.go and cmd/screenreader-mcp/check_update.go.
// USED BY: domain/controllers/update_check.go.
package releases

import (
	"context"
	"encoding/json"
	"fmt"

	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

const FeedURL = "https://marlon-sousa.com/screen-readers-mcp/releases.json"

const schemaVersion = 1

type Feed struct {
	fetcher adapterports.Fetcher
	url     string
}

var _ ports.ReleaseFeed = (*Feed)(nil)

func NewFeed(fetcher adapterports.Fetcher, url string) *Feed {
	return &Feed{fetcher: fetcher, url: url}
}

type feedDocument struct {
	Schema     int                       `json:"schema"`
	Components map[string][]releaseEntry `json:"components"`
}

type releaseEntry struct {
	Version    string `json:"version"`
	Protocol   int    `json:"protocol"`
	Prerelease bool   `json:"prerelease"`
	Notes      string `json:"notes"`
}

// Fetch refuses a schema it does not know, since a newer one may mean something these fields do not say.
func (f *Feed) Fetch(ctx context.Context) (entities.ReleaseFeed, error) {
	body, err := f.fetcher.Fetch(ctx, f.url)
	if err != nil {
		return entities.ReleaseFeed{}, err
	}
	var document feedDocument
	if err := json.Unmarshal(body, &document); err != nil {
		return entities.ReleaseFeed{}, fmt.Errorf("%s is not a release feed: %w", f.url, err)
	}
	if document.Schema != schemaVersion {
		return entities.ReleaseFeed{}, fmt.Errorf("%s has feed schema %d; this server reads schema %d",
			f.url, document.Schema, schemaVersion)
	}
	feed := entities.ReleaseFeed{Components: map[string][]entities.Release{}}
	for component, entries := range document.Components {
		for _, entry := range entries {
			feed.Components[component] = append(feed.Components[component], entities.Release{
				Version:    entry.Version,
				Protocol:   entry.Protocol,
				Prerelease: entry.Prerelease,
				Notes:      entry.Notes,
			})
		}
	}
	return feed, nil
}
