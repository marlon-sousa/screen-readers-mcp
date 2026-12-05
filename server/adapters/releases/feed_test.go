// screenreader-mcp adapters -- Feed against a fake fetcher.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package releases_test

import (
	"context"
	"errors"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/releases"
)

type fetcher struct {
	body string
	err  error
	url  string
}

func (f *fetcher) Fetch(_ context.Context, url string) ([]byte, error) {
	f.url = url
	return []byte(f.body), f.err
}

func TestTheFeedIsDecodedIntoReleases(t *testing.T) {
	source := &fetcher{body: `{"schema": 1, "generated": "2026-12-05T12:00:00Z", "components": {
		"server": [{"version": "0.1.0-alpha.2", "tag": "server-v0.1.0-alpha.2", "protocol": 1,
			"prerelease": true, "notes": "https://example.org/notes", "assets": [], "future": 7}],
		"nvda-bridge": []}}`}
	feed, err := releases.NewFeed(source, "https://example.org/releases.json").Fetch(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	if source.url != "https://example.org/releases.json" {
		t.Errorf("fetched %q", source.url)
	}
	server := feed.Components["server"]
	if len(server) != 1 || server[0].Version != "0.1.0-alpha.2" || server[0].Protocol != 1 ||
		!server[0].Prerelease || server[0].Notes != "https://example.org/notes" {
		t.Errorf("got %+v", server)
	}
}

func TestANewerSchemaIsRefused(t *testing.T) {
	_, err := releases.NewFeed(&fetcher{body: `{"schema": 2, "components": {}}`}, "u").Fetch(context.Background())
	if err == nil || !strings.Contains(err.Error(), "schema 2") {
		t.Errorf("got %v", err)
	}
}

func TestAMissingSchemaIsRefused(t *testing.T) {
	if _, err := releases.NewFeed(&fetcher{body: `{}`}, "u").Fetch(context.Background()); err == nil {
		t.Error("accepted")
	}
}

func TestSomethingElseIsRefused(t *testing.T) {
	if _, err := releases.NewFeed(&fetcher{body: `<html>`}, "u").Fetch(context.Background()); err == nil {
		t.Error("accepted")
	}
}

func TestAFetchFailureIsReturned(t *testing.T) {
	offline := errors.New("offline")
	if _, err := releases.NewFeed(&fetcher{err: offline}, "u").Fetch(context.Background()); !errors.Is(err, offline) {
		t.Errorf("got %v", err)
	}
}
