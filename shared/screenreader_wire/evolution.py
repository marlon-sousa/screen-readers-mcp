# screenreader-wire -- what the contract may change once a version of it has been released.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
#
# ROLE: supporting construct, a pure checker comparing the published schema against the released baseline.
# USED BY: scripts/drift.py --freeze.
#
# Stdlib-only and never synced into the addon.

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

__all__ = ["check_evolution"]

#: Keywords that describe a fragment without changing its type; compared by their own rules.
_ANNOTATIONS = frozenset({"default", "x-ignorable", "x-requires", "x-open", "title", "enum"})


def check_evolution(baseline: Mapping[str, Any], current: Mapping[str, Any]) -> list[str]:
	"""Every way ``current`` breaks a peer built against ``baseline``, one sentence each, naming the path."""
	return _Checker(baseline, current).run()


class _Checker:
	def __init__(self, baseline: Mapping[str, Any], current: Mapping[str, Any]) -> None:
		self._old = baseline
		self._new = current
		self._old_features = _enum_values(baseline, "Feature")
		self._violations: list[str] = []

	def run(self) -> list[str]:
		if self._old.get("protocolVersion") != self._new.get("protocolVersion"):
			self._say("protocolVersion", "changed; a new version is a new specs/wire/vN/ directory")
			return self._violations
		self._defs()
		for section in ("envelope", "preamble"):
			old_part = _mapping(self._old.get(section))
			new_part = _mapping(self._new.get(section))
			for name, old_fragment in old_part.items():
				path = f"{section}.{name}"
				if name not in new_part:
					self._say(path, "was removed")
				else:
					self._fragment(path, old_fragment, new_part[name])
		self._commands()
		self._key_notation(
			"keyNotation", _mapping(self._old.get("keyNotation")), _mapping(self._new.get("keyNotation"))
		)
		return self._violations

	def _say(self, path: str, what: str) -> None:
		self._violations.append(f"{path}: {what}.")

	def _defs(self) -> None:
		old_defs = _mapping(self._old.get("$defs"))
		new_defs = _mapping(self._new.get("$defs"))
		for name, new_def in new_defs.items():
			if new_def.get("type") == "object" and new_def.get("additionalProperties") is not True:
				self._say(f"$defs.{name}", "additionalProperties must stay true")
		for name, old_def in old_defs.items():
			path = f"$defs.{name}"
			if name not in new_defs:
				self._say(path, "was removed or renamed")
				continue
			self._object(path, old_def, new_defs[name])

	def _object(self, path: str, old: Mapping[str, Any], new: Mapping[str, Any]) -> None:
		old_props = _mapping(old.get("properties"))
		new_props = _mapping(new.get("properties"))
		old_required = set(cast("list[str]", old.get("required", [])))
		for added in sorted(set(cast("list[str]", new.get("required", []))) - old_required):
			self._say(f"{path}.{added}", "is required, and a peer built before it never sends it")
		for name, old_prop in old_props.items():
			if name not in new_props:
				self._say(f"{path}.{name}", "was removed or renamed")
				continue
			self._property(f"{path}.{name}", old_prop, new_props[name])
		for name in sorted(set(new_props) - set(old_props)):
			self._added_property(f"{path}.{name}", new_props[name])

	def _property(self, path: str, old: Mapping[str, Any], new: Mapping[str, Any]) -> None:
		if ("default" in old) != ("default" in new) or old.get("default") != new.get("default"):
			self._say(
				path, f"default changed from {old.get('default', 'none')!r} to {new.get('default', 'none')!r}"
			)
		for keyword in ("x-ignorable", "x-requires"):
			if old.get(keyword) != new.get(keyword):
				self._say(path, f"{keyword} changed; a released peer already decided by the old one")
		self._fragment(path, old, new)

	def _added_property(self, path: str, new: Mapping[str, Any]) -> None:
		if "default" not in new:
			self._say(path, "was added with no default, so a peer that omits it cannot be read")
		requires = new.get("x-requires")
		if requires is not None:
			if requires in self._old_features:
				self._say(
					path, f"requires {requires!r}, which released bridges already list without knowing it"
				)
		elif new.get("x-ignorable") is not True:
			self._say(path, "was added without declaring ignorable() or requires(feature)")

	def _fragment(self, path: str, old: Any, new: Any) -> None:
		old_m = _mapping(old)
		new_m = _mapping(new)
		if {
			k: v
			for k, v in old_m.items()
			if k not in _ANNOTATIONS and k not in ("items", "anyOf", "additionalProperties")
		} != {
			k: v
			for k, v in new_m.items()
			if k not in _ANNOTATIONS and k not in ("items", "anyOf", "additionalProperties")
		}:
			self._say(path, "changed type")
			return
		if old_m.get("title") != new_m.get("title"):
			self._say(path, f"enum renamed from {old_m.get('title')!r} to {new_m.get('title')!r}")
		if "enum" in old_m or "enum" in new_m:
			self._enum(path, old_m, new_m)
		if "items" in old_m or "items" in new_m:
			self._fragment(f"{path}[]", old_m.get("items"), new_m.get("items"))
		old_extra = old_m.get("additionalProperties")
		new_extra = new_m.get("additionalProperties")
		if isinstance(old_extra, dict) or isinstance(new_extra, dict):
			self._fragment(f"{path}{{}}", old_extra, new_extra)
		old_any = cast("list[Any]", old_m.get("anyOf", []))
		new_any = cast("list[Any]", new_m.get("anyOf", []))
		if len(old_any) != len(new_any):
			self._say(path, "changed type")
			return
		for old_option, new_option in zip(old_any, new_any, strict=True):
			self._fragment(path, old_option, new_option)

	def _enum(self, path: str, old: Mapping[str, Any], new: Mapping[str, Any]) -> None:
		old_values = cast("list[str]", old.get("enum", []))
		new_values = cast("list[str]", new.get("enum", []))
		for value in old_values:
			if value not in new_values:
				self._say(path, f"lost the value {value!r}")
		added = [v for v in new_values if v not in old_values]
		if added and old.get("x-open") is not True:
			self._say(path, f"is a closed enum and gained {', '.join(map(repr, added))}")
		if old.get("x-open") != new.get("x-open"):
			self._say(path, "changed between open and closed")

	def _commands(self) -> None:
		old_commands = _mapping(self._old.get("commands"))
		new_commands = _mapping(self._new.get("commands"))
		for name, old_command in old_commands.items():
			path = f"commands.{name}"
			if name not in new_commands:
				self._say(path, "was removed or renamed")
				continue
			new_command = _mapping(new_commands[name])
			if old_command.get("feature") != new_command.get("feature"):
				self._say(
					path,
					f"moved from feature {old_command.get('feature')!r} to {new_command.get('feature')!r}",
				)
			for part in ("params", "result"):
				if old_command.get(part) is None or new_command.get(part) is None:
					if (old_command.get(part) is None) != (new_command.get(part) is None):
						self._say(f"{path}.{part}", "appeared or disappeared")
					continue
				self._fragment(f"{path}.{part}", old_command[part], new_command[part])
		for name in sorted(set(new_commands) - set(old_commands)):
			feature = _mapping(new_commands[name]).get("feature")
			if feature is None or feature in self._old_features:
				self._say(
					f"commands.{name}",
					f"is new and names feature {feature!r}; a new command needs a feature the baseline lacks",
				)

	def _key_notation(self, path: str, old: Mapping[str, Any], new: Mapping[str, Any]) -> None:
		for key, old_value in old.items():
			here = f"{path}.{key}"
			if key not in new:
				self._say(here, "was removed")
			elif isinstance(old_value, dict):
				self._key_notation(here, cast("Mapping[str, Any]", old_value), _mapping(new[key]))
			elif new[key] != old_value:
				self._say(here, f"changed from {old_value!r} to {new[key]!r}")


def _mapping(value: Any) -> Mapping[str, Any]:
	return cast("Mapping[str, Any]", value) if isinstance(value, dict) else {}


def _enum_values(schema: Mapping[str, Any], title: str) -> set[str]:
	"""The values of every enum fragment titled ``title``, wherever the schema inlines one."""
	found: set[str] = set()

	def walk(node: Any) -> None:
		if isinstance(node, dict):
			fragment = cast("dict[str, Any]", node)
			if fragment.get("title") == title and "enum" in fragment:
				found.update(cast("list[str]", fragment["enum"]))
			for child in fragment.values():
				walk(child)
		elif isinstance(node, list):
			for child in cast("list[Any]", node):
				walk(child)

	walk(schema)
	return found
