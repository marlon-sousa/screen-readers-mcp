// screenreader-mcp domain -- SemVer, Release and ReleaseFeed: which published release is an update.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: entity; the published releases of every component, and the rule that picks an update from them.
// BUILT BY: adapters/releases/feed.go, from the site's releases.json.
// READ BY: domain/controllers/update_check.go.
package entities

import (
	"fmt"
	"slices"
	"strconv"
	"strings"
)

// SemVer is a Semantic Versioning 2.0.0 version; build metadata is dropped because it takes no part in precedence.
type SemVer struct {
	Major, Minor, Patch uint64
	Pre                 []string
}

func ParseSemVer(text string) (SemVer, error) {
	core, _, _ := strings.Cut(text, "+")
	core, pre, hasPre := strings.Cut(core, "-")
	parts := strings.Split(core, ".")
	if len(parts) != 3 {
		return SemVer{}, fmt.Errorf("%q is not a version of the form MAJOR.MINOR.PATCH", text)
	}
	var numbers [3]uint64
	for i, part := range parts {
		n, err := numeric(part)
		if err != nil {
			return SemVer{}, fmt.Errorf("%q is not a version: %w", text, err)
		}
		numbers[i] = n
	}
	version := SemVer{Major: numbers[0], Minor: numbers[1], Patch: numbers[2]}
	if hasPre {
		version.Pre = strings.Split(pre, ".")
		if slices.Contains(version.Pre, "") {
			return SemVer{}, fmt.Errorf("%q has an empty pre-release identifier", text)
		}
	}
	return version, nil
}

func numeric(part string) (uint64, error) {
	if part == "" || (len(part) > 1 && part[0] == '0') {
		return 0, fmt.Errorf("%q is not a number without leading zeros", part)
	}
	return strconv.ParseUint(part, 10, 64)
}

func (v SemVer) Prerelease() bool { return len(v.Pre) > 0 }

// Compare is negative when v precedes other, zero when they have equal precedence, and positive otherwise.
func (v SemVer) Compare(other SemVer) int {
	for _, pair := range [3][2]uint64{{v.Major, other.Major}, {v.Minor, other.Minor}, {v.Patch, other.Patch}} {
		if pair[0] != pair[1] {
			if pair[0] < pair[1] {
				return -1
			}
			return 1
		}
	}
	switch {
	case !v.Prerelease() && !other.Prerelease():
		return 0
	case !v.Prerelease():
		return 1
	case !other.Prerelease():
		return -1
	}
	for i := 0; i < len(v.Pre) && i < len(other.Pre); i++ {
		if c := compareIdentifier(v.Pre[i], other.Pre[i]); c != 0 {
			return c
		}
	}
	return len(v.Pre) - len(other.Pre)
}

// compareIdentifier ranks numeric identifiers numerically and below every alphanumeric one.
func compareIdentifier(a, b string) int {
	na, errA := strconv.ParseUint(a, 10, 64)
	nb, errB := strconv.ParseUint(b, 10, 64)
	switch {
	case errA == nil && errB == nil:
		if na == nb {
			return 0
		}
		if na < nb {
			return -1
		}
		return 1
	case errA == nil:
		return -1
	case errB == nil:
		return 1
	}
	return strings.Compare(a, b)
}

type Release struct {
	Version    string
	Protocol   int
	Prerelease bool
	Notes      string
}

// ReleaseFeed is keyed by component name, which is a release tag's prefix: server, nvda-bridge.
type ReleaseFeed struct {
	Components map[string][]Release
}

// Update names a newer release of a component than the one running.
type Update struct {
	Component string
	Current   string
	Latest    string
	Notes     string
}

// UpdateFor is false when the running version is unparseable, or no release of the same component and protocol is
// newer; a pre-release is a candidate only when the running version is one.
func (f ReleaseFeed) UpdateFor(component, running string, protocol int) (Update, bool) {
	current, err := ParseSemVer(running)
	if err != nil {
		return Update{}, false
	}
	var best Release
	var bestVersion SemVer
	found := false
	for _, release := range f.Components[component] {
		version, err := ParseSemVer(release.Version)
		if err != nil || release.Protocol != protocol {
			continue
		}
		if (release.Prerelease || version.Prerelease()) && !current.Prerelease() {
			continue
		}
		if version.Compare(current) <= 0 || (found && version.Compare(bestVersion) <= 0) {
			continue
		}
		best, bestVersion, found = release, version, true
	}
	if !found {
		return Update{}, false
	}
	return Update{Component: component, Current: running, Latest: best.Version, Notes: best.Notes}, true
}
