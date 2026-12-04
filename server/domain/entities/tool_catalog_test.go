// screenreader-mcp domain -- ToolCatalog's tests.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package entities_test

import (
	"slices"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

func catalog() entities.ToolCatalog {
	return entities.NewToolCatalog([]entities.ToolGate{
		{Name: "list_readers"},
		{Name: "connect_reader"},
		{Name: "disconnect_reader"},
		{Name: "status"},
		{Name: "get_speech", Feature: entities.FeatureQuerySpeech},
		{Name: "get_last_speech", Feature: entities.FeatureQuerySpeech},
		{Name: "get_braille", Feature: entities.FeatureQueryBraille},
		{Name: "press_gesture", Feature: entities.FeatureInputKeys},
	})
}

func TestAllIsEveryToolInRegistryOrder(t *testing.T) {
	want := []string{
		"list_readers", "connect_reader", "disconnect_reader", "status",
		"get_speech", "get_last_speech", "get_braille", "press_gesture",
	}
	if got := catalog().All(); !slices.Equal(got, want) {
		t.Errorf("All() = %v, want %v", got, want)
	}
}

func TestAllTakesNoAnnouncedFeaturesAtAll(t *testing.T) {
	first := catalog().All()
	second := catalog().All()

	if !slices.Equal(first, second) {
		t.Errorf("All() = %v then %v; the advertised list must be a constant", first, second)
	}
	if !slices.Contains(first, "get_braille") {
		t.Error("All() omitted get_braille; every tool is advertised regardless of feature")
	}
}

func TestFeatureOfDistinguishesOurToolsFromStrangers(t *testing.T) {
	feature, known := catalog().FeatureOf("get_braille")
	if !known || feature != entities.FeatureQueryBraille {
		t.Errorf("FeatureOf(get_braille) = %q, %v; want query.braille, true", feature, known)
	}

	feature, known = catalog().FeatureOf("list_readers")
	if !known || feature != "" {
		t.Errorf("FeatureOf(list_readers) = %q, %v; want ungated, true", feature, known)
	}

	if _, known := catalog().FeatureOf("nonsense"); known {
		t.Error("FeatureOf(nonsense) claimed to know a tool that does not exist")
	}
}

func TestFeaturesAreTheDistinctGatesSorted(t *testing.T) {
	want := []entities.Feature{
		entities.FeatureInputKeys, entities.FeatureQueryBraille, entities.FeatureQuerySpeech,
	}
	if got := catalog().Features(); !slices.Equal(got, want) {
		t.Errorf("Features() = %v, want %v", got, want)
	}
}

func TestTheCatalogCopiesTheGatesItWasGiven(t *testing.T) {
	gates := []entities.ToolGate{{Name: "get_braille", Feature: entities.FeatureQueryBraille}}
	built := entities.NewToolCatalog(gates)

	gates[0].Name = "mutated"

	if got := built.All(); !slices.Equal(got, []string{"get_braille"}) {
		t.Errorf("All() = %v after the caller edited its slice; want the built table", got)
	}
}
