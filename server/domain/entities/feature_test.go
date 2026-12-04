// screenreader-mcp domain -- tests for feature.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package entities_test

import (
	"testing"

	"github.com/google/go-cmp/cmp"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

func TestSetHasWhatWasListed(t *testing.T) {
	set := entities.NewSet([]string{"query.speech", "input.keys"})

	if !set.Has(entities.FeatureQuerySpeech) {
		t.Error("query.speech was listed but Has says otherwise")
	}
	if set.Has(entities.FeatureQueryBraille) {
		t.Error("query.braille was not listed but Has says it was")
	}
}

func TestZeroSetHasNothing(t *testing.T) {
	var set entities.Set

	if set.Has(entities.FeatureQuerySpeech) {
		t.Error("the zero set claims a feature")
	}
	if got := set.All(); len(got) != 0 {
		t.Errorf("the zero set is not empty: %v", got)
	}
}

func TestUnknownFeaturesAreRetainedNotRejected(t *testing.T) {
	set := entities.NewSet([]string{"query.speech", "input.keys.hold", "query.telepathy"})

	if !set.Has(entities.FeatureQuerySpeech) {
		t.Error("a known feature was lost among unknown ones")
	}
	if diff := cmp.Diff([]string{"input.keys.hold", "query.speech", "query.telepathy"}, set.Strings()); diff != "" {
		t.Errorf("listed set (-want +got):\n%s", diff)
	}
}

func TestAllIsSortedAndDeduplicated(t *testing.T) {
	set := entities.NewSet([]string{"query.state", "query.focus", "query.state"})

	want := []entities.Feature{entities.FeatureQueryFocus, entities.FeatureQueryState}
	if diff := cmp.Diff(want, set.All()); diff != "" {
		t.Errorf("All() (-want +got):\n%s", diff)
	}
}

func TestMissingIsEveryDeclaredFeatureNotListed(t *testing.T) {
	listed := entities.AllFeatures()[1:]
	set := entities.NewSet(nil)
	for _, f := range listed {
		set = entities.NewSet(append(set.Strings(), string(f)))
	}

	if diff := cmp.Diff([]entities.Feature{entities.FeatureInputKeys}, set.Missing()); diff != "" {
		t.Errorf("Missing() (-want +got):\n%s", diff)
	}
}

func TestEveryDeclaredFeatureHasAMeaning(t *testing.T) {
	for _, feature := range entities.AllFeatures() {
		if feature.Meaning() == "" {
			t.Errorf("%q has no meaning; a feature an agent is shown and cannot "+
				"interpret is the gap the meanings exist to close", feature)
		}
	}
}

func TestAnUndeclaredFeatureHasNoMeaning(t *testing.T) {
	if meaning := entities.Feature("query.telepathy").Meaning(); meaning != "" {
		t.Errorf("an undeclared feature was glossed as %q", meaning)
	}
}

func TestEveryDeclaredFeatureHasWords(t *testing.T) {
	for _, feature := range entities.AllFeatures() {
		if feature.Words() == "" {
			t.Errorf("%q has no words for the sentence of what a reader does not offer", feature)
		}
	}
}
