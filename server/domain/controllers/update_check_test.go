// screenreader-mcp domain -- UpdateCheck against a fake feed.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package controllers_test

import (
	"context"
	"errors"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
)

func publishedFeed() *fakes.FakeReleaseFeed {
	return fakes.NewFakeReleaseFeed(map[string][]entities.Release{
		"server":      {{Version: "0.1.0-alpha.3", Protocol: 1, Prerelease: true, Notes: "server notes"}},
		"nvda-bridge": {{Version: "0.1.0-alpha.3", Protocol: 1, Prerelease: true, Notes: "bridge notes"}},
	})
}

func TestUpdatesNameTheServerAndTheConnectedBridge(t *testing.T) {
	check := controllers.NewUpdateCheck(publishedFeed(), "0.1.0-alpha.2", 1)
	if err := check.Run(context.Background()); err != nil {
		t.Fatal(err)
	}
	updates := check.Updates("NVDA", "0.1.0-alpha.1")
	if len(updates) != 2 {
		t.Fatalf("got %+v", updates)
	}
	if updates[0].Component != "server" || updates[0].Latest != "0.1.0-alpha.3" || updates[0].Notes != "server notes" {
		t.Errorf("server update %+v", updates[0])
	}
	if updates[1].Component != "nvda-bridge" || updates[1].Current != "0.1.0-alpha.1" {
		t.Errorf("bridge update %+v", updates[1])
	}
}

func TestABridgeWithNoVersionChecksOnlyTheServer(t *testing.T) {
	check := controllers.NewUpdateCheck(publishedFeed(), "0.1.0-alpha.2", 1)
	_ = check.Run(context.Background())
	if updates := check.Updates("nvda", ""); len(updates) != 1 || updates[0].Component != "server" {
		t.Errorf("got %+v", updates)
	}
}

func TestNothingIsReportedBeforeTheCheckAnswers(t *testing.T) {
	check := controllers.NewUpdateCheck(publishedFeed(), "0.1.0-alpha.2", 1)
	if updates := check.Updates("nvda", "0.1.0-alpha.1"); updates != nil {
		t.Errorf("got %+v", updates)
	}
}

func TestAFailedCheckReportsNothing(t *testing.T) {
	feed := publishedFeed()
	feed.Err = errors.New("offline")
	check := controllers.NewUpdateCheck(feed, "0.1.0-alpha.2", 1)
	if err := check.Run(context.Background()); err == nil {
		t.Error("the error was swallowed")
	}
	if updates := check.Updates("nvda", "0.1.0-alpha.1"); updates != nil {
		t.Errorf("got %+v", updates)
	}
}

func TestATurnedOffCheckReportsNothing(t *testing.T) {
	var check *controllers.UpdateCheck
	if updates := check.Updates("nvda", "0.1.0-alpha.1"); updates != nil {
		t.Errorf("got %+v", updates)
	}
}

func TestACurrentServerHasNoUpdate(t *testing.T) {
	check := controllers.NewUpdateCheck(publishedFeed(), "0.1.0-alpha.3", 1)
	_ = check.Run(context.Background())
	if updates := check.Updates("", ""); len(updates) != 0 {
		t.Errorf("got %+v", updates)
	}
}
