// screenreader-mcp domain -- SemVer precedence and the update rule.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package entities_test

import (
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

func TestPrecedenceFollowsTheSemVerExample(t *testing.T) {
	ordered := []string{
		"1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta", "1.0.0-beta.2", "1.0.0-beta.11",
		"1.0.0-rc.1", "1.0.0", "1.0.1", "1.1.0", "2.0.0",
	}
	for i := 0; i+1 < len(ordered); i++ {
		a, err := entities.ParseSemVer(ordered[i])
		if err != nil {
			t.Fatal(err)
		}
		b, err := entities.ParseSemVer(ordered[i+1])
		if err != nil {
			t.Fatal(err)
		}
		if a.Compare(b) >= 0 || b.Compare(a) <= 0 {
			t.Errorf("%s should precede %s", ordered[i], ordered[i+1])
		}
	}
}

func TestBuildMetadataTakesNoPartInPrecedence(t *testing.T) {
	a, _ := entities.ParseSemVer("1.0.0+linux")
	b, _ := entities.ParseSemVer("1.0.0")
	if a.Compare(b) != 0 {
		t.Errorf("1.0.0+linux and 1.0.0 compare %d", a.Compare(b))
	}
}

func TestMalformedVersionsAreRefused(t *testing.T) {
	for _, text := range []string{"", "1", "1.2", "1.2.3.4", "01.2.3", "1.2.x", "1.2.3-", "1.2.3-alpha..1", "v1.2.3"} {
		if _, err := entities.ParseSemVer(text); err == nil {
			t.Errorf("%q was accepted", text)
		}
	}
}

func feed(releases ...entities.Release) entities.ReleaseFeed {
	return entities.ReleaseFeed{Components: map[string][]entities.Release{"server": releases}}
}

func TestThePreReleaseUserIsOfferedTheNewestRelease(t *testing.T) {
	f := feed(
		entities.Release{Version: "0.1.0-alpha.2", Protocol: 1, Prerelease: true, Notes: "two"},
		entities.Release{Version: "0.1.0-alpha.3", Protocol: 1, Prerelease: true, Notes: "three"},
		entities.Release{Version: "0.1.0-alpha.1", Protocol: 1, Prerelease: true},
	)
	update, ok := f.UpdateFor("server", "0.1.0-alpha.1", 1)
	if !ok || update.Latest != "0.1.0-alpha.3" || update.Notes != "three" || update.Current != "0.1.0-alpha.1" {
		t.Errorf("got %+v, %v", update, ok)
	}
}

func TestAStableUserIsNotOfferedAPreRelease(t *testing.T) {
	f := feed(entities.Release{Version: "1.1.0-beta.1", Protocol: 1, Prerelease: true})
	if update, ok := f.UpdateFor("server", "1.0.0", 1); ok {
		t.Errorf("offered %+v", update)
	}
}

func TestAPreReleaseUserIsOfferedTheStableRelease(t *testing.T) {
	f := feed(entities.Release{Version: "0.1.0", Protocol: 1})
	if update, ok := f.UpdateFor("server", "0.1.0-alpha.2", 1); !ok || update.Latest != "0.1.0" {
		t.Errorf("got %+v, %v", update, ok)
	}
}

func TestAnotherProtocolIsNeverOffered(t *testing.T) {
	f := feed(entities.Release{Version: "2.0.0", Protocol: 2})
	if update, ok := f.UpdateFor("server", "1.0.0", 1); ok {
		t.Errorf("offered %+v", update)
	}
}

func TestTheRunningVersionIsNotAnUpdate(t *testing.T) {
	f := feed(entities.Release{Version: "1.0.0", Protocol: 1}, entities.Release{Version: "0.9.0", Protocol: 1})
	if update, ok := f.UpdateFor("server", "1.0.0", 1); ok {
		t.Errorf("offered %+v", update)
	}
}

func TestAnotherComponentAndUnreadableVersionsAreIgnored(t *testing.T) {
	f := entities.ReleaseFeed{Components: map[string][]entities.Release{
		"nvda-bridge": {{Version: "9.0.0", Protocol: 1}},
		"server":      {{Version: "not a version", Protocol: 1}},
	}}
	if update, ok := f.UpdateFor("server", "1.0.0", 1); ok {
		t.Errorf("offered %+v", update)
	}
	if update, ok := f.UpdateFor("server", "development", 1); ok {
		t.Errorf("offered %+v to an unreadable running version", update)
	}
}
