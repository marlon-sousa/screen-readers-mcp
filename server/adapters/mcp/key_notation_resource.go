// screenreader-mcp adapters -- the screenreader://key-notation resource.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter serving `screenreader://key-notation`, rendered from the generated binding's tables.
// BUILT BY: sdk_server.go's Bind.
package mcp

import (
	"context"
	"fmt"
	"slices"
	"strconv"
	"strings"

	sdk "github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
)

const KeyNotationURI = "screenreader://key-notation"

func (s *Server) addKeyNotationResource(sessions SessionSource) {
	s.sdk.AddResource(
		&sdk.Resource{
			URI:      KeyNotationURI,
			Name:     "how to write a key for press_gesture",
			MIMEType: "text/markdown",
			Description: "Every key name press_gesture accepts, written as the platform's own " +
				"documentation writes it, with the other spellings each accepts and the " +
				"names it refuses with a correction. Served for the connected reader's " +
				"platform, or for every platform when nothing is connected. Read it " +
				"when a key was refused as invalidGesture, or before writing a key you " +
				"are not sure of. Which key does WHAT is screenreader://reader-guidance.",
		},
		func(_ context.Context, _ *sdk.ReadResourceRequest) (*sdk.ReadResourceResult, error) {
			return &sdk.ReadResourceResult{Contents: []*sdk.ResourceContents{{
				URI:      KeyNotationURI,
				MIMEType: "text/markdown",
				Text:     keyNotationDocument(connectedPlatform(sessions)),
			}}}, nil
		},
	)
}

// connectedPlatform is empty when nothing is connected or the bridge could not tell.
func connectedPlatform(sessions SessionSource) string {
	connection := sessions.Current()
	if connection == nil {
		return ""
	}
	return connection.Session.Machine.Platform
}

// keyNotationDocument serves every table when platform names none this server has a table for.
func keyNotationDocument(platform string) string {
	tables := wire.KeyNotations()

	var document strings.Builder
	document.WriteString("# Writing keys for press_gesture\n\n")
	document.WriteString("Each item of `gestures` is one key, or several pressed together joined by `+`, " +
		"modifiers first: `control+l`. The items are pressed one after another. Case does not matter. " +
		"A single character is the key that types it on the machine's keyboard layout, and the + key " +
		"itself is `plus`. There is no `kb:` prefix. The whole list is checked before the first key " +
		"is pressed, and a name the platform does not have is refused as `invalidGesture`, naming " +
		"what it would accept -- it is never guessed or translated.\n\n")
	fmt.Fprintf(&document, "`%s` is the screen reader's own key on every reader: `%s+f7`. ",
		wire.ReaderKey, wire.ReaderKey)
	document.WriteString("A reader also accepts its own name for that key, and refuses another reader's: ")
	document.WriteString(aliasSentence(wire.ReaderKeyAliases()))
	document.WriteString("\n")

	chosen, known := tables[wire.Platform(platform)]
	switch {
	case known:
		fmt.Fprintf(&document, "\nThe connected reader runs on `%s`, so this is that platform's table.\n", platform)
		writeTable(&document, platform, chosen, spellings(tables))
	default:
		if platform != "" {
			fmt.Fprintf(&document, "\nThe connected reader runs on `%s`, which has no table here, "+
				"so every table follows.\n", platform)
		}
		names := make([]string, 0, len(tables))
		for name := range tables {
			names = append(names, string(name))
		}
		slices.Sort(names)
		for _, name := range names {
			writeTable(&document, name, tables[wire.Platform(name)], spellings(tables))
		}
	}
	return document.String()
}

func aliasSentence(aliases map[string]string) string {
	readers := make([]string, 0, len(aliases))
	for reader := range aliases {
		readers = append(readers, reader)
	}
	slices.Sort(readers)
	parts := make([]string, 0, len(readers))
	for _, reader := range readers {
		parts = append(parts, fmt.Sprintf("`%s` on %s", aliases[reader], reader))
	}
	return strings.Join(parts, ", ") + ".\n"
}

func writeTable(document *strings.Builder, platform string, notation wire.KeyNotation, written map[string]string) {
	fmt.Fprintf(document, "\n## %s\n\n### Modifiers\n\n", platform)
	writeNames(document, notation.Modifiers)
	document.WriteString("\n### Keys\n\n")
	writeNames(document, notation.Keys)
	if len(notation.Corrections) == 0 {
		return
	}
	document.WriteString("\n### Refused, with the name to write instead\n\n| Written | Write instead |\n|---|---|\n")
	for _, refused := range sortedKeys(notation.Corrections) {
		spelling, known := written[refused]
		if !known {
			spelling = refused
		}
		fmt.Fprintf(document, "| `%s` | `%s` |\n", spelling, notation.Corrections[refused])
	}
}

// writeNames lists each name once, with every other spelling that resolves to it.
func writeNames(document *strings.Builder, spellings map[string]string) {
	others := map[string][]string{}
	for spelling, name := range spellings {
		if spelling != strings.ToLower(name) {
			others[name] = append(others[name], spelling)
		}
		if _, seen := others[name]; !seen {
			others[name] = nil
		}
	}
	document.WriteString("| Name | Also accepted |\n|---|---|\n")
	for _, name := range sortedKeys(others) {
		also := others[name]
		slices.Sort(also)
		quoted := make([]string, 0, len(also))
		for _, spelling := range also {
			quoted = append(quoted, "`"+spelling+"`")
		}
		fmt.Fprintf(document, "| `%s` | %s |\n", name, strings.Join(quoted, ", "))
	}
}

// spellings maps each lower-case name to how a table writes it, so a refused name reads as a platform writes it.
func spellings(tables map[wire.Platform]wire.KeyNotation) map[string]string {
	written := map[string]string{}
	for _, notation := range tables {
		for _, name := range notation.Keys {
			written[strings.ToLower(name)] = name
		}
		for _, name := range notation.Modifiers {
			written[strings.ToLower(name)] = name
		}
	}
	return written
}

func sortedKeys[V any](m map[string]V) []string {
	keys := make([]string, 0, len(m))
	for key := range m {
		keys = append(keys, key)
	}
	slices.SortFunc(keys, naturally)
	return keys
}

// naturally orders a trailing number by value, so f2 comes before f10.
func naturally(a, b string) int {
	stemA, numberA := splitNumber(a)
	stemB, numberB := splitNumber(b)
	if stemA != stemB || numberA < 0 || numberB < 0 {
		return strings.Compare(a, b)
	}
	return numberA - numberB
}

// splitNumber returns -1 for a name with no trailing number.
func splitNumber(name string) (string, int) {
	cut := len(name)
	for cut > 0 && name[cut-1] >= '0' && name[cut-1] <= '9' {
		cut--
	}
	number, err := strconv.Atoi(name[cut:])
	if err != nil {
		return name, -1
	}
	return name[:cut], number
}
