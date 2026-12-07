// screenreader-mcp domain -- the connect_reader tool.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: controller, ungated; the only thing in this server that causes a connection attempt.
// USES: ConnectionControl.Connect, via ToolContext.
// LISTED BY: registry.go.
package tools

import (
	"encoding/json"
	"fmt"
	"strings"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
)

// readerGuidanceURI repeats adapters/mcp.ReaderGuidanceURI because the domain may not import the adapter; an integration test keeps them equal.
const readerGuidanceURI = "screenreader://reader-guidance"

type ConnectReader struct{}

var _ Tool = (*ConnectReader)(nil)

func (t *ConnectReader) Name() string { return "connect_reader" }

func (t *ConnectReader) Feature() entities.Feature { return "" }

func (t *ConnectReader) Description() string {
	return "Open a session with one screen reader. It does NOT change what tools " +
		"you can see -- every tool is advertised from startup -- it changes what " +
		"they can DO: a gated tool refuses until the reader it needs is connected " +
		"and listed the feature. Tries the reader's endpoints in " +
		"the order list_readers shows and reports which one answered. " +
		"Errors if a session is already live -- disconnect_reader first. " +
		"THE PERSON AT THE READER MAY HAVE TO ALLOW THE SESSION: the reader can " +
		"ask them first, and this call then waits up to a minute for their answer. " +
		"If they refuse, or nobody answers, it fails with the code declined, and " +
		"details.by says which: do not connect again until the human you work " +
		"with has agreed to it. " +
		"The result OPENS WITH A SUMMARY: the reader, the operating system, the " +
		"language and keyboard layout, and what this reader does not offer. " +
		"Using a screen reader as its user includes the platform's own " +
		"shortcuts and conventions, in the reader's language -- read machine " +
		"before you write a key or wait for a word. " +
		"It also tells you whether a HUMAN IS EXPECTED at that machine and what " +
		"the reader does about long silences -- read silenceCap before you go " +
		"quiet. " +
		"You must say WHO YOU ARE STANDING IN FOR (persona): it decides what a " +
		"finding from this session means, and it is returned with the stance it " +
		"puts you under -- together with screenreader://reader-guidance, where " +
		"that reader says which of ITS OWN commands your stance may and may not " +
		"use. Read that before you drive. The capture mode, persona and log " +
		"level are fixed for the whole session and cannot be changed without " +
		"reconnecting."
}

func (t *ConnectReader) InputSchema() json.RawMessage {
	return json.RawMessage(`{
	"type": "object",
	"properties": {
		"reader": {
			"type": "string",
			"description": "Which reader to connect to, spelled exactly as list_readers names it. Call that first if you do not know; the set is configuration, so it differs between installations. Required."
		},
		"mode": {
			"type": "string",
			"enum": ["silent", "live"],
			"description": "How speech is captured for this whole session, fixed once and not changeable without reconnecting. \"silent\" captures speech while the human hears nothing; \"live\" leaves the real synthesizer speaking and captures by observation, so ordering and timing are best-effort. CAPTURE IS COMPLETE EITHER WAY: get_speech returns what would have been spoken, and every entry carries its logPosition, so the speech-to-log join works in both modes. PREFER \"silent\" -- it is the right choice for almost every session, and \"live\" is the exception you should be able to name a reason for. Two things decide it, and neither is how much you learn: a live run means everything you do is spoken aloud at somebody's machine for as long as you work, and a live session is paced by AUDIO, so anything the reader reads aloud takes as long to produce as it takes to say, where a silent one has no sound to wait for and can answer far faster. So a wait you tuned in one mode may be badly wrong in the other -- never carry one across without checking it. Choose \"live\" only when a human needs to hear the run as it happens, or when how something SOUNDS is itself what you are testing. Silent carries one obligation: the human hears NOTHING except what you deliberately say to them, so read silenceCap below to learn whether anyone is there, and narrate with announce if they are. WHAT SILENT COSTS IS READER-SPECIFIC -- a reader may be unable to record its own account of text it never actually spoke -- and the connected reader's guidance says what it costs there; connect_reader returns that document in full. A reader that cannot honour the mode you ask for refuses the handshake and says so, so an unsupported mode is an error you see immediately rather than a silent downgrade."
		},
		"persona": {
			"type": "string",
			"enum": ["user", "validator", "expert"],
			"description": "WHAT YOU ARE STANDING IN FOR this session, which decides what a finding from it means. \"user\": an ordinary, NON-EXPERT screen reader user -- your vocabulary is bounded to what this platform's accessibility contract assumes of an ordinary user, plus the reader's ordinary reading commands, and if a task needs anything that reaches past focus (object navigation, a review cursor, a simulated click) THE TASK HAS FAILED rather than being worked around. \"validator\": the same driving vocabulary and the same limits, so that \"reachable\" means the same thing in your report as in theirs, plus introspection to characterise what you find; you may step outside the vocabulary only to characterise a failure you have ALREADY found, never to get past one, and you say so when you do. \"expert\": nothing is off limits -- the reader's own log, configuration and internals are the instruments you came for -- because you are working out how the thing behaves rather than returning a verdict. Read screenreader://guidance for the full profiles before choosing. Fixed for the whole session: a stance cannot be retrofitted onto a run that already happened, so changing it means disconnecting and connecting again."
		},
		"control": {
			"type": "string",
			"enum": ["full", "observe"],
			"description": "Whether you may move the machine this session. Omit for \"full\". \"observe\" is for a session where the PERSON drives and you only watch: the six tools that move the machine (press_gesture, type_text, set_state, set_config, set_log_level, ask_user) are never usable, the bridge refuses them even if called, and the person hears that you cannot type. An observe session also cannot normalise the reader's settings or raise its log level, so passing normalize true or log_level with it is an error. The reader must confirm it: a bridge too old to know the field makes this call fail rather than quietly give you full control. Fixed for the whole session."
		},
		"normalize": {
			"type": "boolean",
			"description": "Ask the reader to move signals this session could not otherwise capture into speech, where the reader offers the same information both ways -- a mode change answered with a SOUND becomes words you can read back. OMIT THIS unless you have a reason: the default differs by capture mode and is the right one in each. A silent session normalises, because the human hears nothing anyway and so loses nothing; a live session does not, because the person at the reader would hear words in place of the sound they chose, and that is theirs to decide. Pass true in a live session when the human has agreed to it, or false in a silent one when the sound behaviour is itself what you are testing. Whatever is actually changed comes back in the normalized field of the result, and every key is restored when the session ends."
		},
		"log_level": {
			"type": "string",
			"enum": ["debug", "io", "debugwarning", "info"],
			"description": "Optionally raise the READER's own diagnostic log verbosity for this session. This is a real, temporary change to the reader's logging, restored when the session ends. Omit to leave it unchanged."
		}
	},
	"required": ["reader", "mode", "persona"],
	"additionalProperties": false
}`)
}

func (t *ConnectReader) OutputSchema() json.RawMessage {
	return json.RawMessage(`{
	"type": "object",
	"properties": {
		"summary": {
			"type": "string",
			"description": "One sentence written from the fields below: the reader and its version, the operating system, the reader's language and the keyboard layout, the capture mode and persona, in words what this reader does not offer, and any newer version of this server or this bridge that has been published. READ IT FIRST."
		},
		"machine": {
			"type": "object",
			"description": "Where the reader runs. An empty string is a field the bridge could not read, never a guess. The platform decides how keys are written (screenreader://key-notation) and which shortcuts exist; the language decides every word you wait for; the layout decides which characters a key produces.",
			"properties": {
				"platform": {"type": "string", "description": "The operating system family: windows or macos, or a name a newer bridge sends."},
				"platformVersion": {"type": "string", "description": "The operating system's own description of itself."},
				"language": {"type": "string", "description": "The reader's language, as a locale code such as pt_BR."},
				"keyboardLayout": {"type": "string", "description": "The active input layout's display name."}
			},
			"required": ["platform", "platformVersion", "language", "keyboardLayout"]
		},
		"reader": {
			"type": "string",
			"description": "The reader that answered."
		},
		"readerVersion": {
			"type": "string",
			"description": "The reader's own version -- the screen reader's, not the bridge add-on's (that is bridgeVersion)."
		},
		"endpoint": {
			"type": "string",
			"description": "Which of the reader's endpoints answered."
		},
		"features": {
			"type": "array",
			"items": {"type": "string"},
			"description": "What this reader listed that it can do, each a name screenreader://tools groups its tools by. This does not change the tool LIST, which is the same before and after connecting; it decides which of those tools will actually run. A tool needing a feature absent from this list answers an error naming it, with a JSON block {\"error\": \"featureNotOffered\", \"feature\": ...}."
		},
		"mode": {
			"type": "string",
			"enum": ["silent", "live"],
			"description": "The capture mode the BRIDGE confirmed, not the one that was asked for. Fixed for the session."
		},
		"persona": {
			"type": "string",
			"enum": ["user", "validator", "expert"],
			"description": "What this session declared it stands for, echoed so the declaration is recorded beside everything the session produces."
		},
		"control": {
			"type": "string",
			"enum": ["full", "observe"],
			"description": "The control mode the BRIDGE confirmed. In observe, the tools that move the machine are not usable."
		},
		"stance": {
			"type": "string",
			"description": "The persona's instruction, in full. Read it: it is what your findings will mean."
		},
		"readerGuidance": {
			"type": "string",
			"description": "Where THIS reader's own account of your stance can be read (screenreader://reader-guidance), for a re-read later. ABSENT when the bridge listed no 'query.guidance' feature, which is the honest answer that this reader publishes none."
		},
		"readerGuidanceText": {
			"type": "string",
			"description": "That account IN FULL, delivered here so you do not have to fetch it: which of THIS reader's own commands your stance may use, and which reach past focus and are therefore outside it. READ IT BEFORE YOU DRIVE -- every tool this server has is advertised from startup, so the tool list does not tell you what this reader can do, and this does. ABSENT when the bridge publishes no guidance, or is an older build that serves it only on request; then read the resource named above."
		},
		"synth": {
			"type": "string",
			"description": "The speech synthesizer the reader is using."
		},
		"logPath": {
			"type": "string",
			"description": "The READER-SIDE session transcript, on the reader's own disk -- a convenience, not a contract: for a remote bridge it names a file you cannot open. For your own complete record read screenreader://session-record."
		},
		"bridgeVersion": {
			"type": "string",
			"description": "The bridge build that answered, distinct from the reader version. Absent when the bridge did not say."
		},
		"silenceCap": {
			"type": "string",
			"description": "WHETHER A HUMAN IS EXPECTED AT THIS MACHINE, and what the reader does about long silences. In a silent session the person at the reader hears nothing except what you deliberately say to them with the announce tool, so a reader may bound how long that can go on: warn them, then restore speech. Read this and act on it -- announce before any stretch of work that does not drive the reader, and you will never meet the cap. You cannot change it: it is set on that machine, deliberately out of your reach."
		},
		"normalized": {
			"type": "array",
			"description": "Reader settings THIS SESSION CHANGED so that signals it could not otherwise capture arrive as speech instead. A reader may answer some actions with a sound rather than words, and a sound is not something a capture can read; where the reader offers the same information as speech, the session may ask for it that way. ABSENT MEANS NOTHING WAS CHANGED and you are driving the reader exactly as its user left it. When it is present, say so in any finding you report: the reader was not in its own configuration. Each entry carries the reader's own key path and its own reason, and every one is restored when the session ends.",
			"items": {
				"type": "object",
				"properties": {
					"keyPath": {"type": "array", "items": {"type": "string"}, "description": "The reader's own config path, outermost key first."},
					"previous": {"description": "What the setting was before this session touched it."},
					"current": {"description": "What it is now, for this session only."},
					"why": {"type": "string", "description": "The reader's own one-line reason this key is one a session may move."}
				},
				"required": ["keyPath", "previous", "current", "why"]
			}
		},
		"updates": {
			"type": "array",
			"description": "Newer releases of this server, or of the connected reader's bridge, that work with what is running: the same wire protocol, and a pre-release only for someone already on one. ABSENT when everything is current, when the check is turned off, or when it could not reach the release list. Mention it to the person once; installing is theirs to do.",
			"items": {
				"type": "object",
				"properties": {
					"component": {"type": "string", "description": "server, or the reader's bridge, as <reader>-bridge."},
					"current": {"type": "string", "description": "The version running now."},
					"latest": {"type": "string", "description": "The newest published version that works with it."},
					"notes": {"type": "string", "description": "Where that release's notes and downloads are."}
				},
				"required": ["component", "current", "latest", "notes"]
			}
		}
	},
	"required": ["summary", "machine", "reader", "readerVersion", "endpoint", "features", "mode", "persona", "control", "stance", "synth", "logPath", "silenceCap"]
}`)
}

type connectParams struct {
	Reader  string `json:"reader"`
	Mode    string `json:"mode"`
	Persona string `json:"persona"`
	// Control empty means full.
	Control  string `json:"control"`
	LogLevel string `json:"log_level"`
	// Normalize is a pointer so that absent means the reader's default, which differs by capture mode.
	Normalize *bool `json:"normalize"`
}

type connectResult struct {
	Summary       string        `json:"summary"`
	Machine       machineResult `json:"machine"`
	Reader        string        `json:"reader"`
	ReaderVersion string        `json:"readerVersion"`
	Endpoint      string        `json:"endpoint"`
	Features      []string      `json:"features"`
	Mode          string        `json:"mode"`
	Persona       string        `json:"persona"`
	Control       string        `json:"control"`
	Stance        string        `json:"stance"`
	// ReaderGuidance is present only when the bridge listed query.guidance.
	ReaderGuidance string `json:"readerGuidance,omitempty"`
	// ReaderGuidanceText is absent when the bridge publishes no guidance or predates the handshake field.
	ReaderGuidanceText string `json:"readerGuidanceText,omitempty"`
	Synth              string `json:"synth"`
	// LogPath is on the reader's disk, so for a remote bridge it names a file this agent cannot open.
	LogPath       string `json:"logPath"`
	BridgeVersion string `json:"bridgeVersion,omitempty"`
	SilenceCap    string `json:"silenceCap"`
	// Normalized is every reader setting this session moved between output channels; omitted when nothing was moved.
	Normalized []normalizedSetting `json:"normalized,omitempty"`
	// Updates is omitted when everything is current, the check is off, or it has not answered.
	Updates []updateResult `json:"updates,omitempty"`
}

type updateResult struct {
	Component string `json:"component"`
	Current   string `json:"current"`
	Latest    string `json:"latest"`
	Notes     string `json:"notes"`
}

func (t *ConnectReader) Execute(ctx ToolContext, params json.RawMessage) (any, error) {
	var request connectParams
	if err := decodeParams(params, &request); err != nil {
		return nil, err
	}

	if request.Reader == "" {
		return nil, fmt.Errorf("reader is required: %s", knownReaders(ctx))
	}

	mode, err := entities.ParseCaptureMode(request.Mode)
	if err != nil {
		return nil, err
	}

	persona, err := entities.ParsePersona(request.Persona)
	if err != nil {
		return nil, err
	}

	control, err := entities.ParseControlMode(request.Control)
	if err != nil {
		return nil, err
	}

	options := ports.SessionOptions{Mode: mode, Persona: persona, Control: control, Normalize: request.Normalize}
	if request.LogLevel != "" {
		level, err := entities.ParseReaderLogLevel(request.LogLevel)
		if err != nil {
			return nil, err
		}
		options.LogLevel = &level
	}

	connection, err := ctx.Control.Connect(request.Reader, options)
	if err != nil {
		return nil, err
	}

	session := connection.Session
	// The port is nil exactly when the bridge did not list query.guidance.
	readerGuidance := ""
	if connection.Guidance != nil {
		readerGuidance = readerGuidanceURI
	}
	readerGuidanceText := ""
	if connection.GuidanceDocument != nil {
		readerGuidanceText = connection.GuidanceDocument.Text
		if readerGuidance == "" {
			readerGuidance = readerGuidanceURI
		}
	}
	updates := ctx.UpdatesFor(session.Reader.Name, session.BridgeVersion)
	return connectResult{
		Summary:       summaryOf(session) + updatesSentence(updates),
		Machine:       machineFrom(session.Machine),
		Reader:        session.Reader.Name,
		ReaderVersion: session.Reader.Version,
		Endpoint:      connection.Endpoint.String(),
		Features:      session.Features.Strings(),
		// The mode the bridge confirmed, not the one that was asked for.
		Mode:               session.Mode.String(),
		Persona:            session.Persona.String(),
		Control:            confirmedControl(session).String(),
		Stance:             session.Persona.Stance(),
		ReaderGuidance:     readerGuidance,
		ReaderGuidanceText: readerGuidanceText,
		Synth:              session.Synth,
		LogPath:            session.LogPath,
		BridgeVersion:      session.BridgeVersion,
		// A nil in either means this bridge did not say.
		SilenceCap: session.SilenceCap.Sentence(session.Attended),
		Normalized: normalizedFrom(session.Normalized),
		Updates:    updatesFrom(updates),
	}, nil
}

// updatesSentence is empty when there is nothing to tell, so the summary says nothing about updates.
func updatesSentence(updates []entities.Update) string {
	if len(updates) == 0 {
		return ""
	}
	words := make([]string, len(updates))
	for i, update := range updates {
		words[i] = fmt.Sprintf("%s %s (running %s)", update.Component, update.Latest, update.Current)
	}
	return " Newer versions are published, which the person may want to know: " + strings.Join(words, ", ") + "."
}

func updatesFrom(updates []entities.Update) []updateResult {
	if len(updates) == 0 {
		return nil
	}
	results := make([]updateResult, len(updates))
	for i, update := range updates {
		results[i] = updateResult{Component: update.Component, Current: update.Current, Latest: update.Latest, Notes: update.Notes}
	}
	return results
}

type machineResult struct {
	Platform        string `json:"platform"`
	PlatformVersion string `json:"platformVersion"`
	Language        string `json:"language"`
	KeyboardLayout  string `json:"keyboardLayout"`
}

func machineFrom(machine entities.Machine) machineResult {
	return machineResult{
		Platform:        machine.Platform,
		PlatformVersion: machine.PlatformVersion,
		Language:        machine.Language,
		KeyboardLayout:  machine.KeyboardLayout,
	}
}

// summaryOf is written from the session's own fields, so it cannot disagree with them.
func summaryOf(session entities.ReaderSession) string {
	machine := session.Machine
	where := machine.PlatformVersion
	if where == "" {
		where = machine.Platform
	}
	if where == "" {
		where = "an operating system it could not tell"
	}
	language := "a language it could not tell"
	if machine.Language != "" {
		language = "language " + machine.Language
	}
	layout := "a keyboard layout it could not tell"
	if machine.KeyboardLayout != "" {
		layout = "the " + machine.KeyboardLayout + " keyboard layout"
	}
	mode := "Silent"
	if session.Mode == entities.CaptureLive {
		mode = "Live"
	}
	summary := fmt.Sprintf("%s %s on %s, in %s, with %s. %s capture, as %s.",
		session.Reader.Name, session.Reader.Version, where, language, layout, mode, session.Persona)
	missing := session.Features.Missing()
	if len(missing) == 0 {
		return summary + " It offers every feature this server knows."
	}
	words := make([]string, len(missing))
	for i, feature := range missing {
		words[i] = fmt.Sprintf("%s (%s)", feature.Words(), feature)
	}
	return summary + " It does not offer: " + strings.Join(words, ", ") + "."
}

func knownReaders(ctx ToolContext) string {
	listing := ctx.Control.List()
	if len(listing.Readers) == 0 {
		return "no readers are configured"
	}
	names := make([]string, 0, len(listing.Readers))
	for _, reader := range listing.Readers {
		names = append(names, reader.Name)
	}
	return fmt.Sprintf("known readers are %v", names)
}

type normalizedSetting struct {
	KeyPath  []string        `json:"keyPath"`
	Previous json.RawMessage `json:"previous"`
	Current  json.RawMessage `json:"current"`
	Why      string          `json:"why"`
}

// normalizedFrom returns nil for an empty list, so the field is omitted rather than sent as [].
func normalizedFrom(settings []entities.NormalizedSetting) []normalizedSetting {
	if len(settings) == 0 {
		return nil
	}
	disclosed := make([]normalizedSetting, 0, len(settings))
	for _, setting := range settings {
		disclosed = append(disclosed, normalizedSetting{
			KeyPath:  setting.KeyPath,
			Previous: setting.Previous,
			Current:  setting.Current,
			Why:      setting.Why,
		})
	}
	return disclosed
}

// confirmedControl reads an empty control as full: a session built before the field existed moved the machine.
func confirmedControl(session entities.ReaderSession) entities.ControlMode {
	if session.Control == "" {
		return entities.ControlFull
	}
	return session.Control
}
