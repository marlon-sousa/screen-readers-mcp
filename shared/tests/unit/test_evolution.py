# Tests for screenreader_wire/evolution.py. Stdlib + pytest only, desktop Python.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from screenreader_wire import evolution as e

_V1 = Path(__file__).resolve().parents[3] / "specs" / "wire" / "v1"


def _baseline() -> dict[str, Any]:
	return {
		"protocolVersion": 1,
		"$defs": {
			"Params": {
				"type": "object",
				"properties": {
					"text": {"type": "string"},
					"timeout": {"type": "number", "default": 5.0},
					"mode": {"title": "Mode", "type": "string", "enum": ["a", "b"]},
				},
				"required": ["text"],
				"additionalProperties": True,
			},
			"Result": {
				"type": "object",
				"properties": {
					"features": {
						"type": "array",
						"items": {
							"title": "Feature",
							"type": "string",
							"enum": ["query.speech"],
							"x-open": True,
						},
					},
				},
				"additionalProperties": True,
			},
		},
		"envelope": {"request": {"$ref": "#/$defs/Params"}},
		"preamble": {},
		"commands": {
			"getSpeech": {
				"feature": "query.speech",
				"params": {"$ref": "#/$defs/Params"},
				"result": {"$ref": "#/$defs/Result"},
			},
		},
		"keyNotation": {"readerKey": "sr", "platforms": {"windows": {"keys": {"esc": "escape"}}}},
	}


def _params(schema: dict[str, Any]) -> dict[str, Any]:
	params: dict[str, Any] = schema["$defs"]["Params"]
	return params


def test_an_unchanged_schema_has_nothing_to_say() -> None:
	assert e.check_evolution(_baseline(), _baseline()) == []


def test_the_committed_baseline_against_itself_is_clean() -> None:
	baseline = json.loads((_V1 / "baseline.json").read_text(encoding="utf-8"))
	assert e.check_evolution(baseline, baseline) == []


def test_the_published_schema_only_adds_to_the_baseline() -> None:
	baseline = json.loads((_V1 / "baseline.json").read_text(encoding="utf-8"))
	current = json.loads((_V1 / "schema.json").read_text(encoding="utf-8"))
	assert e.check_evolution(baseline, current) == []


def _violations(change: Callable[[dict[str, Any]], object]) -> list[str]:
	current = _baseline()
	change(current)
	return e.check_evolution(_baseline(), current)


_Change = Callable[[dict[str, Any]], object]

#: Each forbidden change, keyed by what its violation says.
_FORBIDDEN: dict[str, _Change] = {
	"commands.getSpeech: was removed": lambda s: s["commands"].pop("getSpeech"),
	"$defs.Result: was removed": lambda s: s["$defs"].pop("Result"),
	"$defs.Params.timeout: was removed": lambda s: _params(s)["properties"].pop("timeout"),
	"moved from feature": lambda s: s["commands"]["getSpeech"].update(feature="query.log"),
	"$defs.Params.text: changed type": lambda s: _params(s)["properties"]["text"].update(type="integer"),
	"is required": lambda s: _params(s)["required"].append("timeout"),
	"$defs.Params.timeout: default changed": lambda s: _params(s)["properties"]["timeout"].update(
		default=9.0
	),
	"$defs.Params.text: default changed": lambda s: _params(s)["properties"]["text"].update(default=""),
	"lost the value 'b'": lambda s: _params(s)["properties"]["mode"]["enum"].remove("b"),
	"closed enum and gained 'c'": lambda s: _params(s)["properties"]["mode"]["enum"].append("c"),
	"enum renamed": lambda s: _params(s)["properties"]["mode"].update(title="Other"),
	"additionalProperties must stay true": lambda s: _params(s).update(additionalProperties=False),
	"keys.esc: was removed": lambda s: s["keyNotation"]["platforms"]["windows"]["keys"].pop("esc"),
	"protocolVersion: changed": lambda s: s.update(protocolVersion=2),
}


@pytest.mark.parametrize("says", list(_FORBIDDEN))
def test_a_change_the_baseline_forbids_is_named(says: str) -> None:
	assert any(says in violation for violation in _violations(_FORBIDDEN[says]))


def test_an_open_enum_may_gain_a_value() -> None:
	def grow(s: dict[str, Any]) -> None:
		s["$defs"]["Result"]["properties"]["features"]["items"]["enum"].append("query.log")

	assert _violations(grow) == []


def test_an_added_property_must_have_a_default() -> None:
	def add(s: dict[str, Any]) -> None:
		_params(s)["properties"]["hold"] = {"type": "number", "x-ignorable": True}

	assert _violations(add) == [
		"$defs.Params.hold: was added with no default, so a peer that omits it cannot be read."
	]


def test_an_added_property_must_declare_itself() -> None:
	def add(s: dict[str, Any]) -> None:
		_params(s)["properties"]["hold"] = {"type": "number", "default": 0.0}

	assert _violations(add) == [
		"$defs.Params.hold: was added without declaring ignorable() or requires(feature)."
	]


def test_an_added_property_may_be_ignorable() -> None:
	def add(s: dict[str, Any]) -> None:
		_params(s)["properties"]["hint"] = {"type": "string", "default": "", "x-ignorable": True}

	assert _violations(add) == []


def test_an_added_property_may_require_a_new_feature() -> None:
	def add(s: dict[str, Any]) -> None:
		_params(s)["properties"]["hold"] = {
			"type": "number",
			"default": 0.0,
			"x-requires": "query.speech.hold",
		}

	assert _violations(add) == []


def test_an_added_property_may_not_require_a_released_feature() -> None:
	def add(s: dict[str, Any]) -> None:
		_params(s)["properties"]["hold"] = {"type": "number", "default": 0.0, "x-requires": "query.speech"}

	assert "released bridges already list" in _violations(add)[0]


def test_an_added_command_needs_a_new_feature() -> None:
	def add(s: dict[str, Any]) -> None:
		s["commands"]["getNavigator"] = {"feature": "query.speech", "params": None, "result": {}}

	assert "a new command needs a feature the baseline lacks" in _violations(add)[0]


def test_an_added_command_with_a_new_feature_is_allowed() -> None:
	def add(s: dict[str, Any]) -> None:
		s["commands"]["getNavigator"] = {"feature": "query.navigator", "params": None, "result": {}}

	assert _violations(add) == []


def test_an_added_type_and_key_notation_row_are_allowed() -> None:
	def add(s: dict[str, Any]) -> None:
		s["$defs"]["NewThing"] = {"type": "object", "properties": {}, "additionalProperties": True}
		s["keyNotation"]["platforms"]["windows"]["keys"]["f25"] = "f25"

	assert _violations(add) == []


def test_every_violation_is_reported_not_only_the_first() -> None:
	def break_twice(s: dict[str, Any]) -> None:
		s["commands"].pop("getSpeech")
		_params(s)["properties"].pop("timeout")

	assert len(_violations(break_twice)) == 2


def test_the_baseline_is_not_mutated() -> None:
	baseline = _baseline()
	before = copy.deepcopy(baseline)
	e.check_evolution(baseline, _baseline())
	assert baseline == before
