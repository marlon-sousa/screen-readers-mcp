// screenreader-mcp fakes -- FakeReleaseFeed: the ReleaseFeed port double.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: test double for domain/ports/release_feed.go.
// USED BY: tests only; wiring builds adapters/releases/feed.go instead.
package fakes

import (
	"context"
	"sync"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

// FakeReleaseFeed answers Feed, or Err when it is set.
type FakeReleaseFeed struct {
	mu      sync.Mutex
	Feed    entities.ReleaseFeed
	Err     error
	fetches int
}

var _ ports.ReleaseFeed = (*FakeReleaseFeed)(nil)

func NewFakeReleaseFeed(releases map[string][]entities.Release) *FakeReleaseFeed {
	return &FakeReleaseFeed{Feed: entities.ReleaseFeed{Components: releases}}
}

func (f *FakeReleaseFeed) Fetch(ctx context.Context) (entities.ReleaseFeed, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.fetches++
	if err := ctx.Err(); err != nil {
		return entities.ReleaseFeed{}, err
	}
	return f.Feed, f.Err
}

func (f *FakeReleaseFeed) Fetches() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.fetches
}
