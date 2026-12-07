# nvda-mcp shared wire protocol.
# Copyright (C) 2026 Marlon Brandao de Sousa.
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.
#
# Canonical source, copied verbatim into the NVDA addon, where it shares ``sys.modules`` with every
# other addon: it must stay stdlib-only and have no import side effects.

from __future__ import annotations

import dataclasses
import difflib
import enum
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Final, TypeVar, Union, cast, get_args, get_origin, get_type_hints

_T = TypeVar("_T")


def _empty_dict() -> dict[str, Any]:
	return {}


def _empty_str_list() -> list[str]:
	return []


__all__ = [
	"COMMAND_SHAPES",
	"DEFAULT_GRACE_MS",
	"DEFAULT_PIPE_NAME",
	"DEFAULT_PORT",
	"DEFAULT_TYPE_GRACE_MS",
	"KEY_NOTATION",
	"LIFECYCLE_COMMANDS",
	"OPEN_ENUMS",
	"PREAMBLE_SHAPES",
	"PROTOCOL_VERSION",
	"READER_KEY",
	"READER_KEY_ALIASES",
	"WIRE_IGNORABLE",
	"WIRE_REQUIRES",
	"AckResult",
	"AnnounceParams",
	"AskUserParams",
	"AskUserResult",
	"AuthenticateRequest",
	"Authenticated",
	"BrailleResult",
	"BrowseMode",
	"CaptureMode",
	"Command",
	"CommandShape",
	"ConfigResult",
	"ConversationState",
	"DeclinedBy",
	"DocumentSnapshotParams",
	"DocumentSnapshotResult",
	"EchoParams",
	"EchoResult",
	"ErrorCode",
	"ErrorInfo",
	"Feature",
	"FocusInfoResult",
	"GestureNotationError",
	"GesturePress",
	"GestureRefusal",
	"GestureResult",
	"GetBrailleParams",
	"GetConfigParams",
	"GetGuidanceResult",
	"GetLogParams",
	"GetSpeechParams",
	"HelloParams",
	"HelloResult",
	"KeyChord",
	"KeyNotation",
	"LastSpeechResult",
	"ListenToUserResult",
	"LogLevel",
	"LogLevelResult",
	"LogSliceResult",
	"MachineInfo",
	"NextIndexResult",
	"NormalizedSetting",
	"Pending",
	"PendingReason",
	"PingResult",
	"Platform",
	"PreambleType",
	"PressGestureParams",
	"ReaderInfo",
	"RefusalReason",
	"Refused",
	"Request",
	"Response",
	"SetConfigParams",
	"SetLogLevelParams",
	"SetStateParams",
	"SetStateResult",
	"SilenceCapInfo",
	"SnapshotLine",
	"SpeechResult",
	"StateResult",
	"TruncatedBy",
	"TypeParams",
	"TypeResult",
	"UserMessage",
	"ValidationError",
	"WaitForSpeechParams",
	"WaitForSpeechResult",
	"WaitForUserReplyParams",
	"WaitForUserReplyResult",
	"WaitToFinishParams",
	"WaitToFinishResult",
	"decode_message",
	"encode_message",
	"from_dict",
	"ignorable",
	"parse_gesture",
	"parse_gestures",
	"requires",
	"to_dict",
]


#: Bumped on any incompatible wire change; ``hello`` rejects a mismatched pair.
PROTOCOL_VERSION: Final = 1

DEFAULT_PORT: Final = 8765

#: Local-machine-only: PIPE_REJECT_REMOTE_CLIENTS plus an owner-only DACL on the listener.
DEFAULT_PIPE_NAME: Final = r"\\.\pipe\nvdaMcpBridge"


class CaptureMode(StrEnum):
	#: Speech is captured before the synth; the user hears nothing and the real synth stays loaded.
	SILENT = "silent"
	#: Hook ``pre_speechQueued``; the real synth keeps talking.
	LIVE = "live"


class ControlMode(StrEnum):
	#: The agent may move the machine: gestures, typed text, configuration.
	FULL = "full"
	#: The bridge refuses every command that moves the machine; the agent can only watch.
	OBSERVE = "observe"


class LogLevel(StrEnum):
	"""NVDA's logging levels minus OFF; requesting one raises NVDA's own verbosity until teardown."""

	DEBUG = "debug"
	IO = "io"
	DEBUGWARNING = "debugwarning"
	INFO = "info"
	WARNING = "warning"
	ERROR = "error"


class Feature(StrEnum):
	"""One thing a bridge serves whole, listed in ``hello``; a consumer keeps a name it does not know."""

	INPUT_KEYS = "input.keys"
	INPUT_TEXT = "input.text"
	INTERACT_ANNOUNCE = "interact.announce"
	INTERACT_ASK = "interact.ask"
	#: The person can start a conversation and send words.
	INTERACT_LISTEN = "interact.listen"
	QUERY_SPEECH = "query.speech"
	QUERY_BRAILLE = "query.braille"
	QUERY_FOCUS = "query.focus"
	QUERY_STATE = "query.state"
	QUERY_CONFIG = "query.config"
	QUERY_LOG = "query.log"
	#: The reader can hand over its flat browse-mode text buffer whole.
	QUERY_PAGE = "query.page"
	#: Omitted when the bridge has nothing reader-specific to say.
	QUERY_GUIDANCE = "query.guidance"
	CONTROL_SCREEN_READER_STATE = "controlScreenReader.state"
	CONTROL_SCREEN_READER_CONFIG = "controlScreenReader.config"
	CONTROL_SCREEN_READER_LOG_LEVEL = "controlScreenReader.logLevel"


class Platform(StrEnum):
	"""The operating system a reader runs on; a consumer keeps a value it does not know."""

	WINDOWS = "windows"
	MACOS = "macos"


class BrowseMode(StrEnum):
	"""Whether the focus is in a browsable document, and which mode; ``"none"`` means no document."""

	BROWSE = "browse"
	FOCUS = "focus"
	NONE = "none"


class TruncatedBy(StrEnum):
	"""Why a document snapshot stopped; ``NONE`` also when the document ended exactly on a bound."""

	NONE = "none"
	MAX_LINES = "maxLines"
	MAX_CHARS = "maxChars"


class PreambleType(StrEnum):
	"""The ``type`` of each line a TLS connection exchanges before ``hello``."""

	AUTHENTICATE = "authenticate"
	AUTHENTICATED = "authenticated"
	REFUSED = "refused"


class RefusalReason(StrEnum):
	WRONG_PASSWORD = "wrong-password"
	#: The message says when this address may try again.
	LOCKED_OUT = "locked-out"


class ErrorCode(StrEnum):
	"""What a server acts on in a refused command; the error's ``message`` stays the text for people."""

	#: The person is typing a message; the floor is theirs until they send or cancel.
	USER_IS_TYPING = "userIsTyping"
	#: The person sent a message nobody has read yet; ``listenToUser`` reads it.
	LISTEN_FIRST = "listenFirst"
	#: A gesture id the bridge refused before pressing anything; ``data`` carries ``gesture`` and ``reason``.
	INVALID_GESTURE = "invalidGesture"
	#: The person at the reader did not allow the session; ``data`` carries ``by``, a :class:`DeclinedBy`.
	DECLINED = "declined"


class DeclinedBy(StrEnum):
	PERSON = "person"
	#: Nobody answered the prompt in time.
	TIMEOUT = "timeout"


class PendingReason(StrEnum):
	#: The bridge is asking the person whether to allow the session.
	AWAITING_PERSON = "awaitingPerson"


class ConversationState(StrEnum):
	IDLE = "idle"
	#: The person's message dialog is open.
	TYPING = "typing"
	#: At least one message the person sent is unread.
	SENT = "sent"


class Command(StrEnum):
	HELLO = "hello"
	PING = "ping"
	ECHO = "echo"
	PRESS_GESTURE = "pressGesture"
	TYPE_TEXT = "typeText"
	GET_SPEECH = "getSpeech"
	GET_LAST_SPEECH = "getLastSpeech"
	GET_NEXT_SPEECH_INDEX = "getNextSpeechIndex"
	WAIT_FOR_SPEECH = "waitForSpeech"
	WAIT_FOR_SPEECH_TO_FINISH = "waitForSpeechToFinish"
	GET_BRAILLE = "getBraille"
	GET_FOCUS_INFO = "getFocusInfo"
	GET_STATE = "getState"
	SET_STATE = "setState"
	GET_CONFIG = "getConfig"
	SET_CONFIG = "setConfig"
	ANNOUNCE = "announce"
	ASK_USER = "askUser"
	WAIT_FOR_USER_REPLY = "waitForUserReply"
	GET_LOG = "getLog"
	GET_LOG_POSITION = "getLogPosition"
	WAIT_FOR_LOG = "waitForLog"
	SET_LOG_LEVEL = "setLogLevel"
	GET_GUIDANCE = "getGuidance"
	GET_DOCUMENT_SNAPSHOT = "getDocumentSnapshot"
	LISTEN_TO_USER = "listenToUser"
	BYE = "bye"


class ValidationError(ValueError):
	"""Raised by :func:`from_dict`; the message names the offending field path."""


#: Enums whose consumers keep a value they do not know, as its string, instead of rejecting it.
OPEN_ENUMS: Final[frozenset[type[enum.Enum]]] = frozenset({Feature, Platform, ErrorCode})

#: The field-metadata keys ``schema.py`` publishes as ``x-ignorable`` and ``x-requires``.
WIRE_IGNORABLE: Final = "screenreader_wire.ignorable"
WIRE_REQUIRES: Final = "screenreader_wire.requires"


def ignorable() -> Mapping[str, Any]:
	"""Field metadata for a field added after the baseline that an older peer may safely ignore."""
	return {WIRE_IGNORABLE: True}


def requires(feature: Feature) -> Mapping[str, Any]:
	"""Field metadata for a field added after the baseline, sent only to a bridge listing ``feature``."""
	return {WIRE_REQUIRES: feature}


_NONE_TYPE: Final = type(None)


def _union_args(tp: object) -> tuple[Any, ...] | None:
	origin = get_origin(tp)
	if origin is Union:
		return get_args(tp)
	if origin is not None and origin.__class__.__name__ == "UnionType":
		return get_args(tp)
	if type(tp).__name__ == "UnionType":
		return get_args(tp)
	return None


def _coerce(expected: Any, value: Any, path: str) -> Any:
	if expected is Any or expected is object:
		return value

	union = _union_args(expected)
	if union is not None:
		if value is None and _NONE_TYPE in union:
			return None
		errors: list[str] = []
		for arg in union:
			if arg is _NONE_TYPE:
				continue
			try:
				return _coerce(arg, value, path)
			except ValidationError as exc:
				errors.append(str(exc))
		raise ValidationError(f"{path}: value {value!r} matched none of {union}: {'; '.join(errors)}")

	origin = get_origin(expected)
	if origin in (list, tuple):
		if not isinstance(value, list):
			raise ValidationError(f"{path}: expected a list, got {type(value).__name__}")
		items = cast("list[Any]", value)
		(elem_type,) = get_args(expected) or (Any,)
		return [_coerce(elem_type, item, f"{path}[{i}]") for i, item in enumerate(items)]
	if origin is dict:
		if not isinstance(value, Mapping):
			raise ValidationError(f"{path}: expected an object, got {type(value).__name__}")
		mapping = cast("Mapping[Any, Any]", value)
		key_type, val_type = get_args(expected) or (Any, Any)
		return {
			_coerce(key_type, k, f"{path}.<key>"): _coerce(val_type, v, f"{path}.{k}")
			for k, v in mapping.items()
		}

	if isinstance(expected, type) and dataclasses.is_dataclass(expected):
		if not isinstance(value, Mapping):
			raise ValidationError(f"{path}: expected an object, got {type(value).__name__}")
		nested = cast("Mapping[str, Any]", value)
		return from_dict(expected, nested)

	if isinstance(expected, type) and issubclass(expected, enum.Enum):
		try:
			return expected(value)
		except ValueError as exc:
			if expected in OPEN_ENUMS and isinstance(value, str):
				return value
			raise ValidationError(f"{path}: {value!r} is not a valid {expected.__name__}") from exc

	# bool is an int subclass; keep them distinct so a stray ``true`` is never read as ``1``.
	if expected is bool:
		if isinstance(value, bool):
			return value
		raise ValidationError(f"{path}: expected bool, got {type(value).__name__}")
	if expected is int:
		if isinstance(value, bool) or not isinstance(value, int):
			raise ValidationError(f"{path}: expected int, got {type(value).__name__}")
		return value
	if expected is float:
		if isinstance(value, bool) or not isinstance(value, (int, float)):
			raise ValidationError(f"{path}: expected number, got {type(value).__name__}")
		return float(value)
	if expected is str:
		if not isinstance(value, str):
			raise ValidationError(f"{path}: expected str, got {type(value).__name__}")
		return value

	if isinstance(expected, type):
		if isinstance(value, expected):
			return value
		raise ValidationError(f"{path}: expected {expected.__name__}, got {type(value).__name__}")

	# Unknown typing construct: accept rather than reject.
	return value


def from_dict(cls: type[_T], data: Mapping[str, Any]) -> _T:
	"""Build a ``cls`` instance from ``data``, validating types; extra keys are ignored."""
	if not dataclasses.is_dataclass(cls):
		raise ValidationError(f"{getattr(cls, '__name__', cls)!r} is not a dataclass")

	hints = get_type_hints(cls)
	kwargs: dict[str, Any] = {}
	for f in dataclasses.fields(cls):
		if f.name not in data:
			has_default = f.default is not dataclasses.MISSING or f.default_factory is not dataclasses.MISSING
			if has_default:
				continue
			raise ValidationError(f"{cls.__name__}: missing required field {f.name!r}")
		kwargs[f.name] = _coerce(hints[f.name], data[f.name], f"{cls.__name__}.{f.name}")
	return cls(**kwargs)


def to_dict(obj: Any) -> dict[str, Any]:
	if not dataclasses.is_dataclass(obj) or isinstance(obj, type):
		raise ValidationError(f"to_dict expects a dataclass instance, got {type(obj).__name__}")
	return dataclasses.asdict(obj)


def encode_message(obj: Any) -> bytes:
	"""Encode a dataclass (or plain dict) as one UTF-8 JSON line (``\\n``)."""
	payload: Any = to_dict(obj) if dataclasses.is_dataclass(obj) and not isinstance(obj, type) else obj
	return (json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def decode_message(line: bytes | str) -> dict[str, Any]:
	text = line.decode("utf-8") if isinstance(line, bytes) else line
	try:
		parsed: Any = json.loads(text)
	except (ValueError, UnicodeDecodeError) as exc:
		raise ValidationError(f"malformed JSON line: {exc}") from exc
	if not isinstance(parsed, dict):
		raise ValidationError(f"expected a JSON object, got {type(parsed).__name__}")
	return cast("dict[str, Any]", parsed)


@dataclass
class Request:
	id: int
	cmd: str
	params: dict[str, Any] = field(default_factory=_empty_dict)


def _empty_str_dict() -> dict[str, str]:
	return {}


@dataclass
class ErrorInfo:
	message: str
	#: ``None`` means an ordinary failure, the only kind there was before codes existed.
	code: ErrorCode | None = None
	#: The details of ``code``; empty when it has none.
	data: dict[str, str] = field(default_factory=_empty_str_dict)


@dataclass
class Pending:
	"""The bridge is still working on a request and will answer it within ``seconds``."""

	#: A :class:`PendingReason` value, as a plain ``str`` so an unknown reason still reads as waiting.
	reason: str
	seconds: float


@dataclass
class Response:
	"""A bridge→client reply frame: exactly one of ``result``/``error``, or ``pending`` and neither.

	A frame with ``pending`` set is not the answer; the final frame for the same id follows it.
	"""

	id: int
	result: Any = None
	error: ErrorInfo | None = None
	pending: Pending | None = None


def _require_preamble_type(name: str, actual: str, expected: PreambleType) -> None:
	if actual != expected:
		raise ValidationError(f"{name}.type: expected {expected.value!r}, got {actual!r}")


@dataclass
class AuthenticateRequest:
	"""The dialer's first line over TLS, sent only after the bridge's key matched the pin."""

	#: Always :attr:`PreambleType.AUTHENTICATE`; any other value fails validation.
	type: str
	password: str

	def __post_init__(self) -> None:
		_require_preamble_type("AuthenticateRequest", self.type, PreambleType.AUTHENTICATE)


@dataclass
class Authenticated:
	#: Always :attr:`PreambleType.AUTHENTICATED`; any other value fails validation.
	type: str

	def __post_init__(self) -> None:
		_require_preamble_type("Authenticated", self.type, PreambleType.AUTHENTICATED)


@dataclass
class Refused:
	"""The bridge closes the connection after sending this."""

	#: Always :attr:`PreambleType.REFUSED`; any other value fails validation.
	type: str
	#: A :class:`RefusalReason` value, as a plain ``str`` so an unknown reason still reads as a refusal.
	reason: str
	#: For a person to read; never says how many attempts remain.
	message: str

	def __post_init__(self) -> None:
		_require_preamble_type("Refused", self.type, PreambleType.REFUSED)


@dataclass
class HelloParams:
	mode: CaptureMode
	protocolVersion: int
	#: Unset leaves NVDA's current level alone; capture happens either way.
	logLevel: LogLevel | None = None
	#: Moves reader signals a session cannot hear into a channel it can, adding and removing nothing.
	#: ``None`` means the mode's default (silent normalises, live does not); changed keys come back in
	#: :attr:`HelloResult.normalized` and are restored at teardown.
	normalize: bool | None = None
	#: A plain ``str``, not an enum: an unknown persona must degrade, never fail the handshake.
	persona: str = ""
	#: Absent means ``full``. Parsed strictly: an unknown value is a handshake error, never ``full``.
	control: ControlMode = field(default=ControlMode.FULL, metadata=ignorable())


@dataclass(frozen=True)
class ReaderInfo:
	name: str
	version: str


@dataclass(frozen=True)
class MachineInfo:
	"""The machine the reader runs on; an empty string means this bridge cannot tell, never a guess."""

	platform: Platform
	#: The operating system's own description of itself.
	platformVersion: str
	#: The reader's language as a locale code, such as ``pt_BR``.
	language: str
	#: The active input layout's display name.
	keyboardLayout: str


@dataclass(frozen=True)
class SilenceCapInfo:
	"""Whether this reader bounds how long a silent session may keep the human mute; set only there."""

	#: False on a machine its owner declared unattended.
	enabled: bool
	#: Seconds of no audible event before the reader warns its human.
	warnAfterSeconds: float
	#: Seconds before the reader stops suppressing; capture is unaffected.
	liftAfterSeconds: float


@dataclass(frozen=True)
class NormalizedSetting:
	"""One reader setting this session moved between output channels; ``why`` is fixed, untranslated."""

	keyPath: list[str]
	previous: Any
	current: Any
	why: str


def _no_normalized() -> list[NormalizedSetting]:
	return []


@dataclass
class HelloResult:
	protocolVersion: int
	reader: ReaderInfo
	machine: MachineInfo
	#: Each feature this bridge serves whole; an unknown name is kept and enables nothing.
	features: list[Feature]
	mode: CaptureMode
	synth: str
	#: The bridge's session transcript on the reader's disk; a convenience, not a contract.
	logPath: str
	#: The add-on's own version, not the reader's; "unknown" when the bridge cannot determine it.
	bridgeVersion: str = "unknown"
	#: The reader's guidance for the declared persona, as ``getGuidance`` answers it; ``None`` means
	#: this bridge publishes none.
	guidance: GetGuidanceResult | None = None
	#: Whether this machine bounds the silence; ``None`` means this bridge does not say.
	silenceCap: SilenceCapInfo | None = None
	#: Whether a human is expected at the reader's machine, as its owner declared; ``None`` means this
	#: bridge does not say. A consumer that receives the field must not infer it from ``silenceCap``.
	attended: bool | None = None
	#: Every setting this session actually changed; empty means the user's own configuration.
	normalized: list[NormalizedSetting] = field(default_factory=_no_normalized)
	#: The control mode in effect; absent means a bridge that predates it, which enforces none.
	control: ControlMode = field(default=ControlMode.FULL, metadata=ignorable())


@dataclass
class EchoParams:
	payload: Any


@dataclass
class EchoResult:
	payload: Any


#: Grace a mutating command waits, in ms, for the speech it caused; NVDA 2026.1 finishes a
#: keystroke's speech about 124 ms after the gesture.
DEFAULT_GRACE_MS: int = 100

#: ``typeText``'s default: with "speak typed characters" on, no per-character utterance is worth a wait.
DEFAULT_TYPE_GRACE_MS: int = 0


@dataclass
class PressGestureParams:
	#: Gesture ids in the key notation of the reader's platform, pressed in order; see :func:`parse_gesture`.
	gestures: list[str]
	#: Milliseconds to wait after each gesture for the speech it caused; ``0`` opts out.
	graceMs: int = DEFAULT_GRACE_MS
	#: Spoken to the human before the first gesture, audible even in a silent session; empty says nothing.
	announce: str = ""


@dataclass
class TypeParams:
	"""Literal text to insert into whatever holds system focus; control characters are not interpreted."""

	text: str
	#: Defaults to 0; see :data:`DEFAULT_TYPE_GRACE_MS`.
	graceMs: int = DEFAULT_TYPE_GRACE_MS
	announce: str = ""


@dataclass
class GetSpeechParams:
	sinceIndex: int


@dataclass
class SpeechEntry:
	"""One captured utterance, placed on the log journal's timeline.

	In a silent session the journal holds no speech record, so ``logPosition`` is the only link.
	"""

	text: str
	index: int
	logPosition: int
	#: Wall clock when the reader emitted this, not when it was heard, as ``YYYY-MM-DD HH:MM:SS.mmm``.
	emittedAt: str = ""


@dataclass
class SpeechResult:
	#: Oldest first; empty entries are omitted, so ``len(entries)`` is not ``toIndex - fromIndex``.
	entries: list[SpeechEntry]
	fromIndex: int
	toIndex: int


@dataclass
class LastSpeechResult:
	text: str
	index: int
	#: The journal position when this was captured; 0 for the empty sentinel.
	logPosition: int = 0
	#: Wall clock when emitted; empty for the sentinel.
	emittedAt: str = ""


@dataclass
class NextIndexResult:
	index: int


@dataclass
class WaitForSpeechParams:
	text: str
	afterIndex: int | None = None
	timeout: float = 5.0


@dataclass
class WaitForSpeechResult:
	found: bool
	#: Index of the matching sequence, or the next index if not found.
	index: int
	text: str
	#: Journal position of the match; on a miss, the current position.
	logPosition: int = 0
	#: Wall clock of the match; empty on a miss.
	emittedAt: str = ""


@dataclass
class WaitToFinishParams:
	timeout: float = 5.0


@dataclass
class WaitToFinishResult:
	finished: bool


@dataclass
class GetBrailleParams:
	sinceIndex: int


@dataclass
class BrailleEntry:
	"""One braille update, placed on the log journal's timeline; see :class:`SpeechEntry`."""

	text: str
	index: int
	logPosition: int
	#: Wall clock when the reader emitted this update; see :class:`SpeechEntry`.
	emittedAt: str = ""


@dataclass
class BrailleResult:
	#: Oldest first; consecutive identical writes are already dropped.
	entries: list[BrailleEntry]
	fromIndex: int
	toIndex: int


@dataclass
class FocusInfoResult:
	name: str
	role: str
	states: list[str]
	value: str | None
	appModule: str | None


@dataclass
class StateResult:
	#: ``NONE`` when there is no browse document.
	browseMode: BrowseMode
	#: ``"talk"`` / ``"beeps"`` / ``"off"`` / ``"onDemand"``.
	speechMode: str
	sleepMode: bool
	inputHelp: bool


@dataclass
class SetStateParams:
	"""Which modes to arrive at; every field optional.

	``"none"`` is readable but not settable, and ``speechMode``, ``sleepMode`` and ``inputHelp`` are
	refused by name: the first two can leave a human unable to hear, the last disarms every gesture.
	"""

	browseMode: BrowseMode | None = None


@dataclass
class SetStateResult:
	"""The state after the write; ``changed`` names the fields moved, empty when already there."""

	state: StateResult
	changed: list[str] = field(default_factory=_empty_str_list)


@dataclass
class GesturePress:
	"""One dispatched gesture and its half-open slice ``[speechFrom, speechTo)`` of the speech ring.

	Attribution is by dispatch-time coordinate, not causation: speech from gesture n can land after n+1.
	"""

	gesture: str
	speechFrom: int
	speechTo: int


@dataclass
class GestureResult:
	"""What ``pressGesture`` observed within its grace window; it never claims that is all there is."""

	pressed: list[GesturePress]
	#: Every non-empty utterance across the whole call, not repeated per press.
	speech: list[SpeechEntry]
	#: ``speechTo`` is the ``sinceIndex`` to pass next.
	speechFrom: int
	speechTo: int
	#: ``getState``'s fields at the close of the last grace window; ``None`` without the state capability.
	state: StateResult | None = None


@dataclass
class TypeResult:
	"""What ``typeText`` observed; ``typed`` is the length sent, never the text."""

	typed: int
	speech: list[SpeechEntry]
	speechFrom: int
	speechTo: int
	state: StateResult | None = None


@dataclass
class GetConfigParams:
	keyPath: list[str]


@dataclass
class SetConfigParams:
	keyPath: list[str]
	value: Any


@dataclass
class ConfigResult:
	value: Any


@dataclass
class AnnounceParams:
	"""Speak ``text`` to the human at the keyboard, even in silent mode, without touching the synth."""

	text: str


@dataclass
class AckResult:
	ok: bool = True


@dataclass
class PingResult:
	"""``ping``'s reply: the peer is alive, plus what it is doing to speech."""

	ok: bool = True
	#: Whether words are withheld from the human right now; ``None`` from a bridge that does not say.
	suppressing: bool | None = None
	#: ``None`` from a bridge without the ``interact.listen`` feature.
	conversation: ConversationState | None = None


@dataclass
class AskUserParams:
	"""Present a prompt to the human and suspend speech suppression; returns a ticket at once."""

	prompt: str


@dataclass
class AskUserResult:
	ticket: str


@dataclass
class WaitForUserReplyParams:
	"""Poll for the human's answer; ``timeout`` bounds this poll, not the window's 300 s deadline."""

	ticket: str
	timeout: float = 30.0


@dataclass
class WaitForUserReplyResult:
	answered: bool
	#: What the person sent; empty when they acknowledged without words.
	text: str = ""


@dataclass
class UserMessage:
	"""One entry the person queued for the agent, sent or cancelled."""

	#: Empty for a cancellation.
	text: str
	#: True when the person opened the message dialog and sent nothing.
	cancelled: bool
	#: Wall clock on the same clock as ``SpeechEntry.emittedAt``, in its format.
	sentAt: str
	#: The ``askUser`` ticket this answered; ``None`` when it answered none.
	replyTo: str | None = None
	#: Set only when focus did not return where it was before the dialog, naming both places.
	focusNote: str | None = None


@dataclass
class ListenToUserResult:
	"""Every unread message, which this call marks read; it never waits, even while the person types."""

	#: The conversation state after this call.
	state: ConversationState
	#: Oldest first.
	messages: list[UserMessage]


@dataclass
class GetLogParams:
	"""Parameters for ``getLog``.

	``sincePosition``, ``lastSeconds`` and ``commandId`` are mutually exclusive anchors, the last the
	default; ``windows`` alongside either of the others is rejected.
	"""

	#: Defaults to the most recently marked command.
	commandId: int | None = None
	windows: int = 1
	#: A position below the ring's oldest survivor reports ``truncated: true``.
	sincePosition: int | None = None
	lastSeconds: float | None = None
	minLevel: LogLevel | None = None
	contains: list[str] | None = None
	exclude: list[str] | None = None
	#: Which fields to render per record. Default: time, level, module, message.
	fields: list[str] | None = None
	maxEntries: int = 200


@dataclass
class SetLogLevelParams:
	level: LogLevel


@dataclass
class LogLevelResult:
	level: LogLevel
	previous: LogLevel


@dataclass
class LogSliceResult:
	text: str
	entries: int
	#: Number of records that passed the filters, before ``maxEntries``.
	matched: int
	#: True when ``matched > entries``, or the slice had aged out of the ring.
	truncated: bool
	#: Just past the last record considered; pass back as ``sincePosition`` to continue the tail.
	nextPosition: int
	#: Exact for a command anchor; for a position or time anchor, the level in force now.
	capturedAtLevel: LogLevel
	#: ``None`` when anchored by position or time.
	fromCommandId: int | None = None
	#: The farthest command id included, or ``None``, for the same reason.
	toCommandId: int | None = None


@dataclass
class LogPositionResult:
	position: int
	time: str


@dataclass
class WaitForLogParams:
	timeout: float = 5.0
	minLevel: LogLevel | None = None
	contains: list[str] | None = None


@dataclass
class GetGuidanceResult:
	"""The bridge's guidance for the session's persona, as markdown the server never parses."""

	#: Echoed as received, even when unrecognised.
	persona: str
	#: ``False`` with the general text when the bridge has nothing for that persona.
	recognised: bool
	text: str


@dataclass
class DocumentSnapshotParams:
	"""How much of the browse document to render; no fields means the whole document.

	Two bounded calls are two moments, so a document that changes between them yields a stitched read.
	"""

	#: Lines keep their absolute ordinals in the result.
	fromLine: int = 0
	#: Stop after this many lines; ``0`` means no limit.
	maxLines: int = 0
	#: ``0`` means no limit; a budget smaller than the first line still returns that line.
	maxChars: int = 0


@dataclass
class SnapshotLine:
	line: int
	#: As the reader presents it, roles and states included, under the user's own verbosity.
	text: str


def _no_snapshot_lines() -> list[SnapshotLine]:
	return []


@dataclass
class DocumentSnapshotResult:
	#: ``False`` for a dialog, a native app or the desktop: other fields are empty, ``capturedAt`` is set.
	hasDocument: bool
	#: Wall clock at the read, in ``emittedAt``'s format.
	capturedAt: str
	#: The document's own title, best-effort; empty when it has none.
	title: str = ""
	lines: list[SnapshotLine] = field(default_factory=_no_snapshot_lines)
	fromLine: int = 0
	toLine: int = 0
	truncatedBy: TruncatedBy = TruncatedBy.NONE


@dataclass
class WaitForLogResult:
	"""Whether a matching record appeared, and where; a miss is ``found: false``, not an error."""

	found: bool
	#: Where the match landed; on a miss, the journal's current position.
	position: int
	#: The matching record, formatted; empty when not found.
	text: str = ""


@dataclass(frozen=True)
class CommandShape:
	"""The payload types for one wire command; ``params`` is ``None`` when it carries none."""

	params: type | None
	result: type
	#: ``None`` only for the lifecycle commands, which belong to no feature.
	feature: Feature | None


#: Every wire command's param and result types, and its feature; the JSON Schema is generated from this.
COMMAND_SHAPES: Final[Mapping[Command, CommandShape]] = {
	Command.HELLO: CommandShape(HelloParams, HelloResult, None),
	Command.PING: CommandShape(None, PingResult, None),
	Command.ECHO: CommandShape(EchoParams, EchoResult, None),
	Command.PRESS_GESTURE: CommandShape(PressGestureParams, GestureResult, Feature.INPUT_KEYS),
	Command.TYPE_TEXT: CommandShape(TypeParams, TypeResult, Feature.INPUT_TEXT),
	Command.GET_SPEECH: CommandShape(GetSpeechParams, SpeechResult, Feature.QUERY_SPEECH),
	Command.GET_LAST_SPEECH: CommandShape(None, LastSpeechResult, Feature.QUERY_SPEECH),
	Command.GET_NEXT_SPEECH_INDEX: CommandShape(None, NextIndexResult, Feature.QUERY_SPEECH),
	Command.WAIT_FOR_SPEECH: CommandShape(WaitForSpeechParams, WaitForSpeechResult, Feature.QUERY_SPEECH),
	Command.WAIT_FOR_SPEECH_TO_FINISH: CommandShape(
		WaitToFinishParams, WaitToFinishResult, Feature.QUERY_SPEECH
	),
	Command.GET_BRAILLE: CommandShape(GetBrailleParams, BrailleResult, Feature.QUERY_BRAILLE),
	Command.GET_FOCUS_INFO: CommandShape(None, FocusInfoResult, Feature.QUERY_FOCUS),
	Command.GET_STATE: CommandShape(None, StateResult, Feature.QUERY_STATE),
	Command.SET_STATE: CommandShape(SetStateParams, SetStateResult, Feature.CONTROL_SCREEN_READER_STATE),
	Command.GET_CONFIG: CommandShape(GetConfigParams, ConfigResult, Feature.QUERY_CONFIG),
	Command.SET_CONFIG: CommandShape(SetConfigParams, ConfigResult, Feature.CONTROL_SCREEN_READER_CONFIG),
	Command.ANNOUNCE: CommandShape(AnnounceParams, AckResult, Feature.INTERACT_ANNOUNCE),
	Command.ASK_USER: CommandShape(AskUserParams, AskUserResult, Feature.INTERACT_ASK),
	Command.WAIT_FOR_USER_REPLY: CommandShape(
		WaitForUserReplyParams, WaitForUserReplyResult, Feature.INTERACT_ASK
	),
	Command.GET_LOG: CommandShape(GetLogParams, LogSliceResult, Feature.QUERY_LOG),
	Command.GET_LOG_POSITION: CommandShape(None, LogPositionResult, Feature.QUERY_LOG),
	Command.WAIT_FOR_LOG: CommandShape(WaitForLogParams, WaitForLogResult, Feature.QUERY_LOG),
	Command.SET_LOG_LEVEL: CommandShape(
		SetLogLevelParams, LogLevelResult, Feature.CONTROL_SCREEN_READER_LOG_LEVEL
	),
	Command.GET_GUIDANCE: CommandShape(None, GetGuidanceResult, Feature.QUERY_GUIDANCE),
	Command.GET_DOCUMENT_SNAPSHOT: CommandShape(
		DocumentSnapshotParams, DocumentSnapshotResult, Feature.QUERY_PAGE
	),
	Command.LISTEN_TO_USER: CommandShape(None, ListenToUserResult, Feature.INTERACT_LISTEN),
	Command.BYE: CommandShape(None, AckResult, None),
}

#: The shape of each preamble line, keyed by its ``type``; the JSON Schema is generated from this too.
PREAMBLE_SHAPES: Final[Mapping[PreambleType, type]] = {
	PreambleType.AUTHENTICATE: AuthenticateRequest,
	PreambleType.AUTHENTICATED: Authenticated,
	PreambleType.REFUSED: Refused,
}

#: How a session exists, so they belong to no feature.
LIFECYCLE_COMMANDS: Final[frozenset[Command]] = frozenset(
	{Command.HELLO, Command.PING, Command.ECHO, Command.BYE}
)


#: The screen reader's own key, on every platform.
READER_KEY: Final = "sr"

#: Each reader's spelling of :data:`READER_KEY`, keyed by ``ReaderInfo.name``; accepted on that reader only.
READER_KEY_ALIASES: Final[Mapping[str, str]] = {"nvda": "nvda", "voiceover": "vo"}


@dataclass(frozen=True)
class KeyNotation:
	"""One platform's key names as its documentation writes them, each lower-cased spelling to its name."""

	modifiers: Mapping[str, str]
	keys: Mapping[str, str]
	#: Another platform's name for a key this platform names differently; refused, naming this one's.
	corrections: Mapping[str, str]


def _spellings(*groups: tuple[str, ...]) -> dict[str, str]:
	return {spelling.lower(): group[0] for group in groups for spelling in group}


_SHARED_KEYS: Final[tuple[tuple[str, ...], ...]] = (
	("space",),
	("tab",),
	("escape", "esc"),
	("leftArrow", "left"),
	("rightArrow", "right"),
	("upArrow", "up"),
	("downArrow", "down"),
	("home",),
	("end",),
	("pageUp",),
	("pageDown",),
	("capsLock",),
	*((f"f{n}",) for n in range(1, 21)),
	*((f"numpad{n}",) for n in range(10)),
	("numpadPlus",),
	("numpadMinus",),
	("numpadMultiply",),
	("numpadDivide",),
	("numpadDecimal",),
	("numpadEnter",),
)

#: ``delete`` is a different key on each platform: Windows' erases forward and Apple's erases backward.
KEY_NOTATION: Final[Mapping[Platform, KeyNotation]] = {
	Platform.WINDOWS: KeyNotation(
		modifiers=_spellings(("control", "ctrl"), ("alt",), ("shift",), ("windows", "win")),
		keys=_spellings(
			*_SHARED_KEYS,
			("enter",),
			("backspace",),
			("delete",),
			("insert",),
			("applications",),
			("printScreen",),
			("scrollLock",),
			("pause",),
			("numLock",),
			*((f"f{n}",) for n in range(21, 25)),
		),
		corrections={"return": "enter", "forwarddelete": "delete"},
	),
	Platform.MACOS: KeyNotation(
		modifiers=_spellings(("control", "ctrl"), ("option", "alt"), ("shift",), ("command", "cmd"), ("fn",)),
		keys=_spellings(*_SHARED_KEYS, ("return", "enter"), ("delete",), ("forwardDelete",)),
		corrections={"backspace": "delete"},
	),
}

_PLATFORM_NAMES: Final[Mapping[Platform, str]] = {Platform.WINDOWS: "Windows", Platform.MACOS: "macOS"}


class GestureRefusal(StrEnum):
	"""Why a gesture id was refused; travels as ``ErrorInfo.data["reason"]``."""

	MALFORMED = "malformed"
	SOURCE_PREFIX = "sourcePrefix"
	MODIFIER_AFTER_KEY = "modifierAfterKey"
	REPEATED = "repeated"
	NOT_ON_PLATFORM = "notOnPlatform"
	OTHER_READER = "otherReader"
	UNKNOWN_NAME = "unknownName"
	#: Raised by a bridge, not :func:`parse_gesture`: the active layout has no key for the character.
	UNREACHABLE_CHARACTER = "unreachableCharacter"
	#: Raised by a bridge, not :func:`parse_gesture`: the machine's screen reader key cannot be read.
	READER_KEY_UNRESOLVED = "readerKeyUnresolved"


class GestureNotationError(ValidationError):
	"""A gesture id refused before anything was pressed; the message says what would be accepted."""

	def __init__(self, gesture: str, reason: GestureRefusal, message: str) -> None:
		super().__init__(message)
		self.gesture = gesture
		self.reason = reason


@dataclass(frozen=True)
class KeyChord:
	"""One gesture id: the modifiers held, in the order written, while the keys are pressed together.

	A key of one character is that character, lower-cased, for the active layout to place; any longer
	key is a name from :data:`KEY_NOTATION`. No keys means the modifiers are pressed alone.
	"""

	modifiers: tuple[str, ...]
	keys: tuple[str, ...]


def parse_gesture(gesture_id: str, platform: Platform, reader: str) -> KeyChord:
	"""Parse one id in ``platform``'s notation for ``reader``; raises :class:`GestureNotationError`."""
	notation = KEY_NOTATION[platform]
	own_alias = READER_KEY_ALIASES.get(reader)
	name = _PLATFORM_NAMES[platform]

	def refuse(reason: GestureRefusal, why: str) -> GestureNotationError:
		return GestureNotationError(gesture_id, reason, f"{gesture_id!r}: {why}")

	if not gesture_id or any(ch.isspace() for ch in gesture_id):
		raise refuse(
			GestureRefusal.MALFORMED, "a gesture id has no spaces; join keys pressed together with +"
		)
	tokens = gesture_id.split("+")
	if "" in tokens:
		raise refuse(
			GestureRefusal.MALFORMED, "a + with no key beside it; the + key itself is written 'plus'"
		)

	modifiers: list[str] = []
	keys: list[str] = []
	for token in tokens:
		lowered = token.lower()
		if len(token) > 1 and ":" in token:
			rest = gesture_id.split(":", 1)[1]
			raise refuse(GestureRefusal.SOURCE_PREFIX, f"there is no source prefix; write {rest!r}")
		modifier = _modifier(lowered, notation, own_alias)
		if modifier is not None:
			if keys:
				raise refuse(
					GestureRefusal.MODIFIER_AFTER_KEY,
					f"modifiers come before keys, and {token!r} follows one",
				)
			if modifier in modifiers:
				raise refuse(GestureRefusal.REPEATED, f"{token!r} is written twice")
			modifiers.append(modifier)
			continue
		key = _key(token, lowered, notation)
		if key is None:
			raise _unknown(refuse, token, lowered, platform, name, own_alias)
		if key in keys:
			raise refuse(GestureRefusal.REPEATED, f"{token!r} is written twice")
		keys.append(key)
	return KeyChord(tuple(modifiers), tuple(keys))


def parse_gestures(gesture_ids: list[str], platform: Platform, reader: str) -> list[KeyChord]:
	"""Parse every id before any is pressed, so a mistake in one leaves nothing half done."""
	return [parse_gesture(gesture_id, platform, reader) for gesture_id in gesture_ids]


def _modifier(lowered: str, notation: KeyNotation, own_alias: str | None) -> str | None:
	if lowered in (READER_KEY, own_alias):
		return READER_KEY
	return notation.modifiers.get(lowered)


def _key(token: str, lowered: str, notation: KeyNotation) -> str | None:
	if lowered == "plus":
		return "+"
	if len(token) == 1:
		return lowered
	return notation.keys.get(lowered)


def _unknown(
	refuse: Any, token: str, lowered: str, platform: Platform, name: str, own_alias: str | None
) -> GestureNotationError:
	notation = KEY_NOTATION[platform]
	if lowered in READER_KEY_ALIASES.values():
		write = f"'{READER_KEY}'" + (f" or '{own_alias}'" if own_alias else "")
		return refuse(GestureRefusal.OTHER_READER, f"{token!r} is another screen reader's key; write {write}")
	if lowered in notation.corrections:
		return refuse(
			GestureRefusal.NOT_ON_PLATFORM,
			f"{token!r} is not a {name} key name; {name} calls that key {notation.corrections[lowered]!r}",
		)
	for other, other_notation in KEY_NOTATION.items():
		if other is platform:
			continue
		if lowered in other_notation.modifiers:
			own = ", ".join(sorted(set(notation.modifiers.values())))
			return refuse(
				GestureRefusal.NOT_ON_PLATFORM,
				f"{token!r} is not a {name} key; {name}'s modifiers are {own}, "
				f"and {READER_KEY} for the screen reader's",
			)
		if lowered in other_notation.keys:
			return refuse(GestureRefusal.NOT_ON_PLATFORM, f"{token!r} does not exist on {name}")
	known = sorted({*notation.modifiers.values(), *notation.keys.values(), READER_KEY})
	near = difflib.get_close_matches(token, known, n=3)
	hint = f"; did you mean {', '.join(near)}?" if near else ""
	return refuse(GestureRefusal.UNKNOWN_NAME, f"{token!r} is not a key name on {name}{hint}")
