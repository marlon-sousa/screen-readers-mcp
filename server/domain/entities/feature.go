// screenreader-mcp domain -- Feature and Set: what a reader lists that it can do.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: entity; the pure vocabulary of what a reader can do, built from the features hello listed.
// BUILT BY: adapters/bridge/handshake.go, from the wire's feature names.
// READ BY: adapters/bridge/handshake.go, domain/entities/tool_catalog.go and the tool controllers.
package entities

import "slices"

type Feature string

// A bridge may list names beyond these, and Set retains the unknown members.
const (
	FeatureInputKeys Feature = "input.keys"
	FeatureInputText Feature = "input.text"

	FeatureInteractAnnounce Feature = "interact.announce"
	FeatureInteractAsk      Feature = "interact.ask"
	FeatureInteractListen   Feature = "interact.listen"

	FeatureQuerySpeech  Feature = "query.speech"
	FeatureQueryBraille Feature = "query.braille"
	FeatureQueryFocus   Feature = "query.focus"
	FeatureQueryState   Feature = "query.state"
	FeatureQueryConfig  Feature = "query.config"
	FeatureQueryLog     Feature = "query.log"
	FeatureQueryPage    Feature = "query.page"

	// FeatureQueryGuidance gates a resource rather than a tool, so ToolCatalog does not list it.
	FeatureQueryGuidance Feature = "query.guidance"

	FeatureControlState    Feature = "controlScreenReader.state"
	FeatureControlConfig   Feature = "controlScreenReader.config"
	FeatureControlLogLevel Feature = "controlScreenReader.logLevel"
)

func AllFeatures() []Feature {
	return []Feature{
		FeatureInputKeys,
		FeatureInputText,
		FeatureInteractAnnounce,
		FeatureInteractAsk,
		FeatureInteractListen,
		FeatureQuerySpeech,
		FeatureQueryBraille,
		FeatureQueryFocus,
		FeatureQueryState,
		FeatureQueryConfig,
		FeatureQueryLog,
		FeatureQueryPage,
		FeatureQueryGuidance,
		FeatureControlState,
		FeatureControlConfig,
		FeatureControlLogLevel,
	}
}

// Meaning is empty for a name this server does not declare.
func (f Feature) Meaning() string {
	switch f {
	case FeatureInputKeys:
		return "Pressing KEYS as the user would, written as the platform's own documentation " +
			"writes them, wherever the system focus happens to be."
	case FeatureInputText:
		return "Inserting literal TEXT at the focused control, independently of the " +
			"keyboard layout -- content, not commands."
	case FeatureInteractAnnounce:
		return "SPEAKING to the human sitting at the reader, aloud, even while the reader " +
			"itself is silenced."
	case FeatureInteractAsk:
		return "ASKING the human at the reader something you need an answer to, and " +
			"collecting the answer later."
	case FeatureInteractListen:
		return "The HUMAN SPEAKING FIRST: the person at the reader can stop you and send " +
			"you a message at any moment, and until you have listened every other call " +
			"on the reader is refused, saying so."
	case FeatureQuerySpeech:
		return "What the reader SAYS -- its utterances, captured as they are produced, " +
			"readable by index and waitable on."
	case FeatureQueryBraille:
		return "What the reader sends to a BRAILLE DISPLAY, which is abbreviated " +
			"differently from what it speaks and carries its own indices."
	case FeatureQueryFocus:
		return "What the reader currently has FOCUS on, described in the reader's own " +
			"vocabulary -- introspection, for asserting rather than for orienting."
	case FeatureQueryState:
		return "Reading the reader's own MODE STATE -- browse or focus mode, speech mode, " +
			"sleep, input help -- which is how you observe the actions it signals with a " +
			"beep rather than with words."
	case FeatureQueryConfig:
		return "Reading the reader's own CONFIGURATION, addressed by a key path into its " +
			"settings tree."
	case FeatureQueryLog:
		return "The reader's own DIAGNOSTIC LOG -- marking it, reading a filtered slice " +
			"of it, and blocking until a record you named appears."
	case FeatureQueryPage:
		return "The whole PAGE the reader is showing, as the flat lines a user arrows " +
			"through -- roles and all, in one call instead of one round trip per line."
	case FeatureQueryGuidance:
		return "The reader's own written GUIDANCE for the persona this session declared. " +
			"It gates a resource rather than a tool: screenreader://reader-guidance."
	case FeatureControlState:
		return "Changing the reader's MODE STATE directly, where the reader allows a " +
			"field to be set."
	case FeatureControlConfig:
		return "Changing the reader's CONFIGURATION for this session, addressed by a key " +
			"path into its settings tree."
	case FeatureControlLogLevel:
		return "Changing how much the reader writes to its DIAGNOSTIC LOG for this " +
			"session; records never emitted cannot be recovered."
	}
	return ""
}

// Words is the feature as a phrase for a sentence, such as "reading braille"; empty for a name this server does not declare.
func (f Feature) Words() string {
	switch f {
	case FeatureInputKeys:
		return "pressing keys"
	case FeatureInputText:
		return "typing text"
	case FeatureInteractAnnounce:
		return "speaking to the person at the reader"
	case FeatureInteractAsk:
		return "asking that person a question"
	case FeatureInteractListen:
		return "letting that person speak first"
	case FeatureQuerySpeech:
		return "reading what it says"
	case FeatureQueryBraille:
		return "reading braille"
	case FeatureQueryFocus:
		return "reading the focus"
	case FeatureQueryState:
		return "reading its mode state"
	case FeatureQueryConfig:
		return "reading its configuration"
	case FeatureQueryLog:
		return "reading its log"
	case FeatureQueryPage:
		return "reading the whole page"
	case FeatureQueryGuidance:
		return "its own guidance"
	case FeatureControlState:
		return "changing its mode state"
	case FeatureControlConfig:
		return "changing its configuration"
	case FeatureControlLogLevel:
		return "changing its log level"
	}
	return ""
}

// A zero Set is a valid empty set.
type Set struct {
	members map[Feature]struct{}
}

func NewSet(listed []string) Set {
	members := make(map[Feature]struct{}, len(listed))
	for _, name := range listed {
		members[Feature(name)] = struct{}{}
	}
	return Set{members: members}
}

func (s Set) Has(f Feature) bool {
	_, ok := s.members[f]
	return ok
}

func (s Set) All() []Feature {
	all := make([]Feature, 0, len(s.members))
	for f := range s.members {
		all = append(all, f)
	}
	slices.Sort(all)
	return all
}

func (s Set) Strings() []string {
	all := s.All()
	out := make([]string, len(all))
	for i, f := range all {
		out[i] = string(f)
	}
	return out
}

// Missing is every feature this server declares that the set lacks, in declaration order.
func (s Set) Missing() []Feature {
	var missing []Feature
	for _, f := range AllFeatures() {
		if !s.Has(f) {
			missing = append(missing, f)
		}
	}
	return missing
}
