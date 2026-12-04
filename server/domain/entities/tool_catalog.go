// screenreader-mcp domain -- ToolCatalog: what gates what.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: entity, the table of which feature gates which tool.
// BUILT BY: domain/controllers/tools/registry.go, from the one hand-written tool list.
// READ BY: adapters/mcp/sdk_server.go and adapters/mcp/tools_resource.go.
//
// No reader name may appear here, only feature names.
package entities

import "sort"

// GatedByItsSteps is a property of the table, not a feature: it never crosses
// the wire and no bridge can list it.
const GatedByItsSteps Feature = "(its steps)"

type ToolGate struct {
	Name string

	// Feature empty means ungated, callable before any session exists.
	Feature Feature
}

type ToolCatalog struct {
	gates []ToolGate
	by    map[string]ToolGate
}

func NewToolCatalog(gates []ToolGate) ToolCatalog {
	by := make(map[string]ToolGate, len(gates))
	for _, gate := range gates {
		by[gate.Name] = gate
	}
	return ToolCatalog{gates: append([]ToolGate(nil), gates...), by: by}
}

// All is every tool, whatever any reader listed; ToolContext enforces features per call.
func (c ToolCatalog) All() []string {
	names := make([]string, 0, len(c.gates))
	for _, gate := range c.gates {
		names = append(names, gate.Name)
	}
	return names
}

func (c ToolCatalog) FeatureOf(name string) (Feature, bool) {
	gate, known := c.by[name]
	return gate.Feature, known
}

func (c ToolCatalog) Features() []Feature {
	seen := map[Feature]struct{}{}
	var all []Feature
	for _, gate := range c.gates {
		if gate.Feature == "" || gate.Feature == GatedByItsSteps {
			continue
		}
		if _, ok := seen[gate.Feature]; ok {
			continue
		}
		seen[gate.Feature] = struct{}{}
		all = append(all, gate.Feature)
	}
	sort.Slice(all, func(i, j int) bool { return all[i] < all[j] })
	return all
}
