# Unit tests for domain/controllers/commands/registry.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from fakes.adapter_factory import FakeAdapterFactory
from fakes.machine_describer import FakeMachineDescriber
from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.domain.controllers.commands.registry import NVDA_FEATURES, build_command_registry


def test_announced_features_match_what_the_bridge_serves() -> None:
	assert set(NVDA_FEATURES) == set(p.Feature)
	assert len(NVDA_FEATURES) == 16


def test_every_feature_is_served_by_a_handler() -> None:
	registry = build_command_registry(FakeAdapterFactory(), FakeMachineDescriber(), "x")
	for command, shape in p.COMMAND_SHAPES.items():
		if shape.feature in NVDA_FEATURES:
			assert command in registry, f"{command} is announced through {shape.feature} but has no handler"


def test_every_wire_command_has_a_handler() -> None:
	registry = build_command_registry(FakeAdapterFactory(), FakeMachineDescriber(), "x")
	for command in p.Command:
		assert command in registry, f"{command} has no handler"


def test_only_hello_is_available_before_hello() -> None:
	registry = build_command_registry(FakeAdapterFactory(), FakeMachineDescriber(), "x")
	before = {cmd for cmd, handler in registry.items() if handler.available_before_hello}
	assert before == {p.Command.HELLO}


def test_only_ping_skips_the_inactivity_reset() -> None:
	registry = build_command_registry(FakeAdapterFactory(), FakeMachineDescriber(), "x")
	non_resetting = {cmd for cmd, handler in registry.items() if not handler.resets_inactivity}
	assert non_resetting == {p.Command.PING}


def test_exactly_the_floor_exempt_commands_answer_while_the_person_holds_it() -> None:
	registry = build_command_registry(FakeAdapterFactory(), FakeMachineDescriber(), "x")
	exempt = {cmd for cmd, handler in registry.items() if handler.allowed_while_floor_held}
	assert exempt == {
		p.Command.PING,
		p.Command.BYE,
		p.Command.LISTEN_TO_USER,
		p.Command.WAIT_FOR_USER_REPLY,
	}


def test_exactly_the_mutating_commands_are_marked() -> None:
	registry = build_command_registry(FakeAdapterFactory(), FakeMachineDescriber(), "x")
	mutating = {cmd for cmd, handler in registry.items() if handler.mutates_reader}
	assert mutating == {
		p.Command.PRESS_GESTURE,
		p.Command.TYPE_TEXT,
		p.Command.SET_CONFIG,
		p.Command.SET_STATE,
		p.Command.ASK_USER,
		p.Command.SET_LOG_LEVEL,
	}
