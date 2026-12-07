# Tests for the shared wire protocol. Stdlib + pytest only, desktop Python.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from screenreader_wire import protocol as p


def test_from_dict_simple_scalars() -> None:
	hp = p.from_dict(p.HelloParams, {"mode": "silent", "protocolVersion": 1})
	assert hp == p.HelloParams(mode=p.CaptureMode.SILENT, protocolVersion=1)


def test_from_dict_applies_defaults_for_missing_optional_fields() -> None:
	w = p.from_dict(p.WaitForSpeechParams, {"text": "hello"})
	assert w == p.WaitForSpeechParams(text="hello", afterIndex=None, timeout=5.0)


def test_from_dict_list_of_str() -> None:
	g = p.from_dict(p.PressGestureParams, {"gestures": ["NVDA+f7", "control+a"]})
	assert g.gestures == ["NVDA+f7", "control+a"]


def test_from_dict_optional_present() -> None:
	w = p.from_dict(p.WaitForSpeechParams, {"text": "x", "afterIndex": 3, "timeout": 2})
	assert w.afterIndex == 3
	# int is widened to float for a float field.
	assert w.timeout == 2.0
	assert isinstance(w.timeout, float)


def test_from_dict_any_field_passes_through() -> None:
	s = p.from_dict(p.SetConfigParams, {"keyPath": ["speech", "synth"], "value": {"a": [1, 2]}})
	assert s.value == {"a": [1, 2]}
	c = p.from_dict(p.ConfigResult, {"value": None})
	assert c.value is None


def test_from_dict_nested_dataclass() -> None:
	@dataclass
	class Outer:
		info: p.ErrorInfo
		count: int

	o = p.from_dict(Outer, {"info": {"message": "boom"}, "count": 2})
	assert o.info == p.ErrorInfo(message="boom")
	assert o.count == 2


def test_from_dict_ignores_extra_keys_for_forward_compat() -> None:
	hp = p.from_dict(p.HelloParams, {"mode": "live", "protocolVersion": 1, "futureField": 99})
	assert hp.mode == "live"


def test_hello_carries_the_persona() -> None:
	hp = p.from_dict(p.HelloParams, {"mode": "silent", "protocolVersion": 1, "persona": "validator"})
	assert hp.persona == "validator"


def test_hello_without_a_persona_still_validates() -> None:
	hp = p.from_dict(p.HelloParams, {"mode": "silent", "protocolVersion": 1})
	assert hp.persona == ""


def test_an_unrecognised_persona_validates_rather_than_raising() -> None:
	hp = p.from_dict(p.HelloParams, {"mode": "silent", "protocolVersion": 1, "persona": "archaeologist"})
	assert hp.persona == "archaeologist"


def test_from_dict_dict_field() -> None:
	req = p.from_dict(p.Request, {"id": 1, "cmd": "ping", "params": {"a": 1, "b": "x"}})
	assert req.params == {"a": 1, "b": "x"}


def test_from_dict_request_default_params() -> None:
	req = p.from_dict(p.Request, {"id": 7, "cmd": "ping"})
	assert req.params == {}


def test_missing_required_field_raises_with_name() -> None:
	with pytest.raises(p.ValidationError, match="protocolVersion"):
		p.from_dict(p.HelloParams, {"mode": "silent"})


def test_wrong_scalar_type_raises_with_path() -> None:
	# `match=` is a regex, so the dot is escaped.
	with pytest.raises(p.ValidationError, match=r"HelloParams\.protocolVersion"):
		p.from_dict(p.HelloParams, {"mode": "silent", "protocolVersion": "one"})


def test_bool_not_accepted_as_int() -> None:
	with pytest.raises(p.ValidationError):
		p.from_dict(p.HelloParams, {"mode": "silent", "protocolVersion": True})


def test_int_not_accepted_as_bool() -> None:
	with pytest.raises(p.ValidationError):
		p.from_dict(p.WaitToFinishResult, {"finished": 1})


def test_list_element_type_checked() -> None:
	with pytest.raises(p.ValidationError, match=r"gestures\[1\]"):
		p.from_dict(p.PressGestureParams, {"gestures": ["ok", 5]})


def test_list_field_rejects_non_list() -> None:
	with pytest.raises(p.ValidationError, match="expected a list"):
		p.from_dict(p.PressGestureParams, {"gestures": "NVDA+f7"})


def test_optional_rejects_wrong_non_none_type() -> None:
	with pytest.raises(p.ValidationError, match="afterIndex"):
		p.from_dict(p.WaitForSpeechParams, {"text": "x", "afterIndex": "nope"})


def test_from_dict_on_non_dataclass_raises() -> None:
	with pytest.raises(p.ValidationError):
		p.from_dict(int, {})  # type: ignore[type-var]


def test_nested_non_mapping_raises() -> None:
	@dataclass
	class Outer:
		info: p.ErrorInfo

	with pytest.raises(p.ValidationError, match="expected an object"):
		p.from_dict(Outer, {"info": [1, 2, 3]})


def test_to_dict_round_trips_params() -> None:
	original = p.WaitForSpeechParams(text="done", afterIndex=4, timeout=3.5)
	assert p.from_dict(p.WaitForSpeechParams, p.to_dict(original)) == original


def test_to_dict_recurses_nested() -> None:
	r = p.Response(id=1, error=p.ErrorInfo(message="bad"))
	assert p.to_dict(r) == {
		"id": 1,
		"result": None,
		"error": {"message": "bad", "code": None, "data": {}},
		"pending": None,
	}


def test_to_dict_rejects_dataclass_type() -> None:
	with pytest.raises(p.ValidationError):
		p.to_dict(p.HelloParams)


def test_response_optional_dataclass_from_dict() -> None:
	resp = p.from_dict(p.Response, {"id": 2, "result": {"ok": True}, "error": None})
	assert resp.result == {"ok": True}
	assert resp.error is None
	resp2 = p.from_dict(p.Response, {"id": 3, "error": {"message": "x"}})
	assert resp2.error == p.ErrorInfo(message="x")


def test_a_pending_frame_carries_neither_result_nor_error() -> None:
	frame = p.Response(id=4, pending=p.Pending(reason=p.PendingReason.AWAITING_PERSON, seconds=60.0))
	decoded = p.from_dict(p.Response, p.decode_message(p.encode_message(frame)))
	assert decoded.pending == p.Pending(reason="awaitingPerson", seconds=60.0)
	assert decoded.result is None
	assert decoded.error is None


def test_an_ordinary_response_is_not_pending() -> None:
	assert p.from_dict(p.Response, {"id": 2, "result": {"ok": True}}).pending is None


def test_a_pending_reason_this_build_does_not_know_still_reads_as_waiting() -> None:
	frame = p.from_dict(p.Response, {"id": 5, "pending": {"reason": "warmingUp", "seconds": 3}})
	assert frame.pending == p.Pending(reason="warmingUp", seconds=3.0)


def test_a_declined_session_says_who_declined_it() -> None:
	wire = {"message": "no", "code": "declined", "data": {"by": p.DeclinedBy.TIMEOUT.value}}
	assert p.to_dict(p.from_dict(p.ErrorInfo, wire)) == wire


def test_encode_message_is_single_newline_terminated_line() -> None:
	raw = p.encode_message(p.Request(id=1, cmd="ping"))
	assert raw.endswith(b"\n")
	assert raw.count(b"\n") == 1
	assert isinstance(raw, bytes)


def test_encode_decode_round_trip() -> None:
	raw = p.encode_message(p.HelloParams(mode=p.CaptureMode.SILENT, protocolVersion=1))
	decoded = p.decode_message(raw)
	assert p.from_dict(p.HelloParams, decoded) == p.HelloParams(mode=p.CaptureMode.SILENT, protocolVersion=1)


@pytest.mark.parametrize(
	"payload",
	[
		"olá café \U0001f600",
		{"nested": [1, 2, {"deep": True}], "n": 3.5, "s": "x"},
		[True, None, "mix", 42],
		"x" * 5000,
	],
)
def test_echo_payload_survives_the_full_stack(payload: Any) -> None:
	raw = p.encode_message(p.EchoResult(payload=payload))
	restored = p.from_dict(p.EchoResult, p.decode_message(raw))
	assert restored.payload == payload


def test_encode_non_ascii_preserved() -> None:
	entry = p.SpeechEntry(text="olá café", index=1, logPosition=0)
	raw = p.encode_message(p.SpeechResult(entries=[entry], fromIndex=0, toIndex=2))
	assert "olá café" in raw.decode("utf-8")


def test_encode_plain_dict() -> None:
	raw = p.encode_message({"id": 1, "result": None})
	assert p.decode_message(raw) == {"id": 1, "result": None}


def test_decode_malformed_json_raises() -> None:
	with pytest.raises(p.ValidationError, match="malformed JSON"):
		p.decode_message(b"{not json")


def test_decode_non_object_raises() -> None:
	with pytest.raises(p.ValidationError, match="expected a JSON object"):
		p.decode_message(b"[1, 2, 3]")


def test_decode_accepts_str_and_bytes() -> None:
	assert p.decode_message('{"a": 1}') == {"a": 1}
	assert p.decode_message(b'{"a": 1}') == {"a": 1}


def test_protocol_version_is_one() -> None:
	assert p.PROTOCOL_VERSION == 1


def test_default_port() -> None:
	assert p.DEFAULT_PORT == 8765


def test_default_pipe_name() -> None:
	assert p.DEFAULT_PIPE_NAME == r"\\.\pipe\nvdaMcpBridge"


def test_capture_modes() -> None:
	assert {m.value for m in p.CaptureMode} == {"silent", "live"}


def test_from_dict_coerces_str_to_enum_member() -> None:
	hp = p.from_dict(p.HelloParams, {"mode": "live", "protocolVersion": 1})
	assert hp.mode is p.CaptureMode.LIVE
	assert isinstance(hp.mode, p.CaptureMode)


def test_from_dict_rejects_value_outside_the_enum() -> None:
	with pytest.raises(p.ValidationError, match="not a valid CaptureMode"):
		p.from_dict(p.HelloParams, {"mode": "shouting", "protocolVersion": 1})


def test_command_set_matches_plan_v1() -> None:
	expected = {
		"hello",
		"ping",
		"echo",
		"pressGesture",
		"typeText",
		"getSpeech",
		"getLastSpeech",
		"getNextSpeechIndex",
		"waitForSpeech",
		"waitForSpeechToFinish",
		"getBraille",
		"getFocusInfo",
		"getState",
		"setState",
		"getConfig",
		"setConfig",
		"announce",
		"askUser",
		"waitForUserReply",
		"getLog",
		"getLogPosition",
		"waitForLog",
		"setLogLevel",
		"getGuidance",
		"getDocumentSnapshot",
		"listenToUser",
		"bye",
	}
	assert {c.value for c in p.Command} == expected


_MACHINE = p.MachineInfo(
	platform=p.Platform.WINDOWS, platformVersion="Windows 11 24H2", language="pt_BR", keyboardLayout="ABNT2"
)
_MACHINE_WIRE: dict[str, Any] = {
	"platform": "windows",
	"platformVersion": "Windows 11 24H2",
	"language": "pt_BR",
	"keyboardLayout": "ABNT2",
}


def test_hello_result_serializes_all_fields() -> None:
	hr = p.HelloResult(
		protocolVersion=1,
		reader=p.ReaderInfo(name="nvda", version="2026.1.0"),
		machine=_MACHINE,
		features=[p.Feature.QUERY_SPEECH, p.Feature.INPUT_KEYS],
		mode=p.CaptureMode.SILENT,
		synth="oneCore",
		logPath=r"C:\x\session.log",
	)
	d = p.to_dict(hr)
	assert set(d) == {
		"protocolVersion",
		"reader",
		"machine",
		"features",
		"mode",
		"synth",
		"logPath",
		"bridgeVersion",
		"guidance",
		"silenceCap",
		"attended",
		"normalized",
		"control",
	}
	assert d["control"] == "full"
	assert d["reader"] == {"name": "nvda", "version": "2026.1.0"}
	assert d["machine"] == _MACHINE_WIRE
	assert d["features"] == ["query.speech", "input.keys"]
	assert d["bridgeVersion"] == "unknown"


def test_hello_result_round_trips_reader_machine_and_features() -> None:
	original = p.HelloResult(
		protocolVersion=1,
		reader=p.ReaderInfo(name="nvda", version="2026.1.0"),
		machine=_MACHINE,
		features=list(p.Feature),
		mode=p.CaptureMode.LIVE,
		synth="oneCore",
		logPath="/x/session.log",
	)
	restored = p.from_dict(p.HelloResult, p.decode_message(p.encode_message(original)))
	assert restored == original
	assert isinstance(restored.reader, p.ReaderInfo)
	assert isinstance(restored.machine, p.MachineInfo)
	assert all(isinstance(f, p.Feature) for f in restored.features)


def test_features_are_the_catalogue() -> None:
	assert {f.value for f in p.Feature} == {
		"input.keys",
		"input.text",
		"interact.announce",
		"interact.ask",
		"interact.listen",
		"query.speech",
		"query.braille",
		"query.focus",
		"query.state",
		"query.config",
		"query.log",
		"query.page",
		"query.guidance",
		"controlScreenReader.state",
		"controlScreenReader.config",
		"controlScreenReader.logLevel",
	}


def test_every_feature_names_at_least_one_command() -> None:
	named = {shape.feature for shape in p.COMMAND_SHAPES.values()}
	assert set(p.Feature) <= named


def test_only_the_lifecycle_commands_belong_to_no_feature() -> None:
	assert {c for c, shape in p.COMMAND_SHAPES.items() if shape.feature is None} == p.LIFECYCLE_COMMANDS


def test_document_snapshot_params_default_to_the_whole_document() -> None:
	params = p.from_dict(p.DocumentSnapshotParams, {})
	assert (params.fromLine, params.maxLines, params.maxChars) == (0, 0, 0)


def test_document_snapshot_result_round_trips_with_its_lines() -> None:
	original = p.DocumentSnapshotResult(
		hasDocument=True,
		capturedAt="2026-08-22 14:31:07.412",
		title="BlindTec",
		lines=[p.SnapshotLine(line=0, text="heading level 1 BlindTec")],
		fromLine=0,
		toLine=1,
		truncatedBy=p.TruncatedBy.MAX_LINES,
	)
	restored = p.from_dict(p.DocumentSnapshotResult, p.decode_message(p.encode_message(original)))
	assert restored == original
	assert isinstance(restored.lines[0], p.SnapshotLine)
	assert isinstance(restored.truncatedBy, p.TruncatedBy)


def test_no_document_is_a_false_and_not_an_absence() -> None:
	result = p.DocumentSnapshotResult(hasDocument=False, capturedAt="2026-08-22 14:31:07.412")
	d = p.to_dict(result)
	assert d["hasDocument"] is False
	assert d["lines"] == []
	assert d["truncatedBy"] == "none"


def test_truncated_by_has_no_null() -> None:
	assert {m.value for m in p.TruncatedBy} == {"none", "maxLines", "maxChars"}


def test_a_feature_this_build_does_not_know_is_kept_as_its_name() -> None:
	hello = p.from_dict(
		p.HelloResult,
		{
			"protocolVersion": 1,
			"reader": {"name": "nvda", "version": "x"},
			"machine": _MACHINE_WIRE,
			"features": ["query.speech", "query.telepathy"],
			"mode": "live",
			"synth": "oneCore",
			"logPath": "/x",
		},
	)
	assert hello.features == [p.Feature.QUERY_SPEECH, "query.telepathy"]


def test_a_platform_this_build_does_not_know_is_kept_as_its_name() -> None:
	machine = p.from_dict(p.MachineInfo, {**_MACHINE_WIRE, "platform": "android"})
	assert machine.platform == "android"


def test_an_error_code_this_build_does_not_know_is_kept_as_its_name() -> None:
	assert p.from_dict(p.ErrorInfo, {"message": "x", "code": "somethingNew"}).code == "somethingNew"


def test_a_closed_enum_still_refuses_a_value_it_does_not_know() -> None:
	with pytest.raises(p.ValidationError, match="not a valid CaptureMode"):
		p.from_dict(p.HelloParams, {"mode": "loud", "protocolVersion": 1})


def test_the_open_enums_are_the_three_a_bridge_grows() -> None:
	assert {p.Feature, p.Platform, p.ErrorCode} == p.OPEN_ENUMS


def test_log_levels_match_nvdas_own_valid_values() -> None:
	assert {m.value for m in p.LogLevel} == {"debug", "io", "debugwarning", "info", "warning", "error"}


def test_hello_params_default_log_level_is_none() -> None:
	hp = p.from_dict(p.HelloParams, {"mode": "silent", "protocolVersion": 1})
	assert hp.logLevel is None


def test_hello_params_accepts_a_requested_log_level() -> None:
	hp = p.from_dict(p.HelloParams, {"mode": "silent", "protocolVersion": 1, "logLevel": "debug"})
	assert hp.logLevel is p.LogLevel.DEBUG


def test_hello_params_rejects_an_unknown_log_level() -> None:
	with pytest.raises(p.ValidationError, match="not a valid LogLevel"):
		p.from_dict(p.HelloParams, {"mode": "silent", "protocolVersion": 1, "logLevel": "verbose"})


def test_command_shapes_cover_every_command() -> None:
	assert set(p.COMMAND_SHAPES) == set(p.Command)
	for command, shape in p.COMMAND_SHAPES.items():
		assert shape.result is not None, command
		if shape.params is not None:
			assert isinstance(shape.params, type)


@pytest.mark.parametrize(
	"cls,payload",
	[
		(p.GetSpeechParams, {"sinceIndex": 0}),
		(p.GetBrailleParams, {"sinceIndex": 3}),
		(p.WaitToFinishParams, {}),
		(p.GetConfigParams, {"keyPath": ["speech", "synth"]}),
		(
			p.FocusInfoResult,
			{"name": "OK", "role": "button", "states": [], "value": None, "appModule": "notepad"},
		),
		(
			p.StateResult,
			{"browseMode": "focus", "speechMode": "talk", "sleepMode": False, "inputHelp": False},
		),
		# "none" is a string in the closed set, not null.
		(p.StateResult, {"browseMode": "none", "speechMode": "beeps", "sleepMode": True, "inputHelp": False}),
	],
)
def test_representative_payloads_validate(cls: type[Any], payload: dict[str, Any]) -> None:
	obj = p.from_dict(cls, payload)
	out = p.to_dict(obj)
	for k, v in payload.items():
		assert out[k] == v


def test_hello_result_carries_the_guidance_document() -> None:
	hr = p.HelloResult(
		protocolVersion=1,
		reader=p.ReaderInfo(name="nvda", version="2026.1.0"),
		machine=_MACHINE,
		features=[p.Feature.QUERY_GUIDANCE],
		mode=p.CaptureMode.SILENT,
		synth="oneCore",
		logPath=r"C:\x\session.log",
		guidance=p.GetGuidanceResult(persona="user", recognised=True, text="# how to drive"),
	)

	back = p.from_dict(p.HelloResult, p.to_dict(hr))

	assert back.guidance is not None
	assert back.guidance.persona == "user"
	assert back.guidance.recognised is True
	assert back.guidance.text == "# how to drive"


def test_a_hello_result_without_guidance_still_decodes() -> None:
	back = p.from_dict(
		p.HelloResult,
		{
			"protocolVersion": 1,
			"reader": {"name": "nvda", "version": "2026.1.0"},
			"machine": _MACHINE_WIRE,
			"features": ["query.speech"],
			"mode": "silent",
			"synth": "oneCore",
			"logPath": r"C:\x\session.log",
		},
	)

	assert back.guidance is None


def test_silence_cap_rides_in_the_handshake() -> None:
	hr = p.HelloResult(
		protocolVersion=1,
		reader=p.ReaderInfo(name="nvda", version="2026.1.0"),
		machine=_MACHINE,
		features=[],
		mode=p.CaptureMode.SILENT,
		synth="oneCore",
		logPath="/tmp/session.log",
		silenceCap=p.SilenceCapInfo(enabled=True, warnAfterSeconds=45.0, liftAfterSeconds=90.0),
	)
	d = p.to_dict(hr)
	assert d["silenceCap"] == {
		"enabled": True,
		"warnAfterSeconds": 45.0,
		"liftAfterSeconds": 90.0,
	}
	assert p.from_dict(p.HelloResult, d).silenceCap == hr.silenceCap


def test_a_bridge_that_does_not_say_is_not_a_protocol_error() -> None:
	d: dict[str, Any] = {
		"protocolVersion": 1,
		"reader": {"name": "nvda", "version": "2026.1.0"},
		"machine": _MACHINE_WIRE,
		"features": [],
		"mode": "silent",
		"synth": "oneCore",
		"logPath": "/tmp/session.log",
	}
	assert p.from_dict(p.HelloResult, d).silenceCap is None


def test_ping_answers_with_its_own_result_carrying_the_suppression_state() -> None:
	assert p.COMMAND_SHAPES[p.Command.PING].result is p.PingResult
	assert p.to_dict(p.PingResult()) == {"ok": True, "suppressing": None, "conversation": None}
	assert p.to_dict(p.PingResult(suppressing=False)) == {
		"ok": True,
		"suppressing": False,
		"conversation": None,
	}


def test_ping_reports_the_conversation_state() -> None:
	restored = p.from_dict(p.PingResult, {"ok": True, "conversation": "typing"})
	assert restored.conversation is p.ConversationState.TYPING


def test_conversation_states_are_idle_typing_and_sent() -> None:
	assert {s.value for s in p.ConversationState} == {"idle", "typing", "sent"}


def test_an_error_carries_a_code_a_server_acts_on() -> None:
	resp = p.from_dict(p.Response, {"id": 4, "error": {"message": "typing", "code": "userIsTyping"}})
	assert resp.error == p.ErrorInfo(message="typing", code=p.ErrorCode.USER_IS_TYPING)


def test_an_error_without_a_code_is_an_ordinary_failure() -> None:
	assert p.from_dict(p.ErrorInfo, {"message": "boom"}).code is None


def test_error_codes_are_the_refusals_a_server_acts_on() -> None:
	assert {c.value for c in p.ErrorCode} == {"userIsTyping", "listenFirst", "invalidGesture", "declined"}


def test_an_error_carries_the_facts_of_its_code() -> None:
	wire = {"message": "no", "code": "invalidGesture", "data": {"gesture": "kb:h", "reason": "sourcePrefix"}}
	assert p.to_dict(p.from_dict(p.ErrorInfo, wire)) == wire


def test_listen_to_user_takes_no_params_and_returns_the_queue() -> None:
	shape = p.COMMAND_SHAPES[p.Command.LISTEN_TO_USER]
	assert shape.params is None
	assert shape.result is p.ListenToUserResult


def test_listen_to_user_result_round_trips_its_messages() -> None:
	original = p.ListenToUserResult(
		state=p.ConversationState.IDLE,
		messages=[
			p.UserMessage(text="Yes", cancelled=False, sentAt="2026-12-03 10:00:00.000", replyTo="t1"),
			p.UserMessage(
				text="",
				cancelled=True,
				sentAt="2026-12-03 10:00:05.000",
				focusNote="Focus was on Save and is now on Desktop.",
			),
		],
	)
	assert p.from_dict(p.ListenToUserResult, p.decode_message(p.encode_message(original))) == original


def test_a_message_that_answered_nothing_carries_no_ticket() -> None:
	message = p.from_dict(p.UserMessage, {"text": "hi", "cancelled": False, "sentAt": ""})
	assert message.replyTo is None
	assert message.focusNote is None


def test_preamble_types_are_the_three_lines_before_hello() -> None:
	assert {t.value for t in p.PreambleType} == {"authenticate", "authenticated", "refused"}


def test_refusal_reasons_are_spelled_with_hyphens() -> None:
	assert {r.value for r in p.RefusalReason} == {"wrong-password", "locked-out"}


def test_preamble_shapes_cover_every_preamble_type() -> None:
	assert set(p.PREAMBLE_SHAPES) == set(p.PreambleType)


def test_authenticate_round_trips_through_a_json_line() -> None:
	original = p.AuthenticateRequest(type=p.PreambleType.AUTHENTICATE, password="olá pw")
	raw = p.encode_message(original)
	assert p.decode_message(raw) == {"type": "authenticate", "password": "olá pw"}
	assert p.from_dict(p.AuthenticateRequest, p.decode_message(raw)) == original


def test_authenticated_is_its_type_alone() -> None:
	assert p.to_dict(p.Authenticated(type=p.PreambleType.AUTHENTICATED)) == {"type": "authenticated"}
	assert p.from_dict(p.Authenticated, {"type": "authenticated"}).type == "authenticated"


def test_refused_carries_its_reason_and_message() -> None:
	refused = p.from_dict(
		p.Refused, {"type": "refused", "reason": "locked-out", "message": "try again at 14:05"}
	)
	assert refused.reason == p.RefusalReason.LOCKED_OUT
	assert refused.message == "try again at 14:05"


def test_an_unknown_refusal_reason_still_reads_as_a_refusal() -> None:
	refused = p.from_dict(p.Refused, {"type": "refused", "reason": "maintenance", "message": "later"})
	assert refused.reason == "maintenance"


@pytest.mark.parametrize(
	"cls,payload",
	[
		(p.AuthenticateRequest, {"type": "refused", "password": "pw"}),
		(p.Authenticated, {"type": "refused"}),
		(p.Refused, {"type": "authenticated", "reason": "locked-out", "message": "x"}),
	],
)
def test_a_line_of_another_preamble_type_fails_validation(cls: type[Any], payload: dict[str, Any]) -> None:
	with pytest.raises(p.ValidationError, match=r"\.type: expected"):
		p.from_dict(cls, payload)


def test_constructing_a_preamble_line_with_the_wrong_type_raises() -> None:
	with pytest.raises(p.ValidationError, match=r"Authenticated\.type"):
		p.Authenticated(type=p.PreambleType.REFUSED)


def test_a_hello_request_is_not_an_authenticate_line() -> None:
	with pytest.raises(p.ValidationError, match="missing required field 'type'"):
		p.from_dict(p.AuthenticateRequest, {"id": 1, "cmd": "hello", "params": {}})


@pytest.mark.parametrize(
	"cls,payload,missing",
	[
		(p.AuthenticateRequest, {"type": "authenticate"}, "password"),
		(p.Refused, {"type": "refused", "message": "x"}, "reason"),
		(p.Refused, {"type": "refused", "reason": "locked-out"}, "message"),
	],
)
def test_every_preamble_field_is_required(cls: type[Any], payload: dict[str, Any], missing: str) -> None:
	with pytest.raises(p.ValidationError, match=missing):
		p.from_dict(cls, payload)


_W = p.Platform.WINDOWS
_M = p.Platform.MACOS


@pytest.mark.parametrize(
	("gesture", "platform", "reader", "modifiers", "keys"),
	[
		("sr+f7", _W, "nvda", ("sr",), ("f7",)),
		("NVDA+f7", _W, "nvda", ("sr",), ("f7",)),
		("vo+f7", _M, "voiceover", ("sr",), ("f7",)),
		("windows+d", _W, "nvda", ("windows",), ("d",)),
		("Ctrl+L", _W, "nvda", ("control",), ("l",)),
		("cmd+q", _M, "voiceover", ("command",), ("q",)),
		("option+shift+leftArrow", _M, "voiceover", ("option", "shift"), ("leftArrow",)),
		("alt+left", _M, "voiceover", ("option",), ("leftArrow",)),
		("leftArrow+rightArrow", _M, "voiceover", (), ("leftArrow", "rightArrow")),
		("control+plus", _W, "nvda", ("control",), ("+",)),
		("windows", _W, "nvda", ("windows",), ()),
		("enter", _M, "voiceover", (), ("return",)),
		("delete", _M, "voiceover", (), ("delete",)),
		("forwardDelete", _M, "voiceover", (), ("forwardDelete",)),
		("numpadEnter", _W, "nvda", (), ("numpadEnter",)),
		("ç", _W, "nvda", (), ("ç",)),
	],
)
def test_parse_gesture_accepts_the_platforms_own_names(
	gesture: str, platform: p.Platform, reader: str, modifiers: tuple[str, ...], keys: tuple[str, ...]
) -> None:
	assert p.parse_gesture(gesture, platform, reader) == p.KeyChord(modifiers, keys)


@pytest.mark.parametrize(
	("gesture", "platform", "reader", "reason", "says"),
	[
		("windows+d", _M, "voiceover", p.GestureRefusal.NOT_ON_PLATFORM, "modifiers are command"),
		("insert", _M, "voiceover", p.GestureRefusal.NOT_ON_PLATFORM, "does not exist on macOS"),
		("backspace", _M, "voiceover", p.GestureRefusal.NOT_ON_PLATFORM, "calls that key 'delete'"),
		("return", _W, "nvda", p.GestureRefusal.NOT_ON_PLATFORM, "calls that key 'enter'"),
		("f21", _M, "voiceover", p.GestureRefusal.NOT_ON_PLATFORM, "does not exist on macOS"),
		("vo+f7", _W, "nvda", p.GestureRefusal.OTHER_READER, "write 'sr' or 'nvda'"),
		("nvda+f7", _M, "voiceover", p.GestureRefusal.OTHER_READER, "write 'sr' or 'vo'"),
		("kb:h", _W, "nvda", p.GestureRefusal.SOURCE_PREFIX, "write 'h'"),
		("control+l l", _W, "nvda", p.GestureRefusal.MALFORMED, "no spaces"),
		("control++", _W, "nvda", p.GestureRefusal.MALFORMED, "'plus'"),
		("", _W, "nvda", p.GestureRefusal.MALFORMED, "no spaces"),
		("a+control", _W, "nvda", p.GestureRefusal.MODIFIER_AFTER_KEY, "before keys"),
		("shift+shift+a", _W, "nvda", p.GestureRefusal.REPEATED, "twice"),
		("pagup", _W, "nvda", p.GestureRefusal.UNKNOWN_NAME, "pageUp"),
	],
)
def test_parse_gesture_refuses_naming_what_would_be_accepted(
	gesture: str, platform: p.Platform, reader: str, reason: p.GestureRefusal, says: str
) -> None:
	with pytest.raises(p.GestureNotationError) as refused:
		p.parse_gesture(gesture, platform, reader)
	assert refused.value.reason is reason
	assert refused.value.gesture == gesture
	assert says in str(refused.value)


def test_parse_gestures_refuses_the_whole_list_for_one_bad_id() -> None:
	with pytest.raises(p.GestureNotationError) as refused:
		p.parse_gestures(["sr+t", "control+home", "kb:h"], _W, "nvda")
	assert refused.value.gesture == "kb:h"


def test_a_reader_with_no_alias_accepts_only_sr() -> None:
	assert p.parse_gesture("sr+a", _W, "jaws") == p.KeyChord(("sr",), ("a",))
	with pytest.raises(p.GestureNotationError, match="write 'sr'"):
		p.parse_gesture("nvda+a", _W, "jaws")


def test_every_platform_names_the_same_shared_keys() -> None:
	windows = set(p.KEY_NOTATION[_W].keys.values())
	macos = set(p.KEY_NOTATION[_M].keys.values())
	assert {"space", "tab", "escape", "pageUp", "f20", "numpad9", "numpadEnter"} <= windows & macos
	assert "delete" in windows & macos


def test_hello_params_default_control_is_full() -> None:
	params = p.from_dict(p.HelloParams, {"mode": "live", "protocolVersion": p.PROTOCOL_VERSION})

	assert params.control is p.ControlMode.FULL


def test_hello_params_parse_observe() -> None:
	params = p.from_dict(
		p.HelloParams, {"mode": "live", "protocolVersion": p.PROTOCOL_VERSION, "control": "observe"}
	)

	assert params.control is p.ControlMode.OBSERVE


def test_hello_params_reject_an_unknown_control_rather_than_reading_it_as_full() -> None:
	with pytest.raises(p.ValidationError):
		p.from_dict(
			p.HelloParams, {"mode": "live", "protocolVersion": p.PROTOCOL_VERSION, "control": "lenient"}
		)
