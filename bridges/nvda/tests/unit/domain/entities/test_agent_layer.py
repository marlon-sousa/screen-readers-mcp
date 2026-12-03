# Unit tests for domain/entities/agent_layer.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import pytest
from nvdaMcpBridge.domain.entities.agent_layer import AgentLayer, LayerAct


def _armed() -> AgentLayer:
	layer = AgentLayer()
	layer.arm()
	return layer


def test_a_new_layer_is_not_armed() -> None:
	assert AgentLayer().armed is False


@pytest.mark.parametrize(
	"key,act",
	[
		("a", LayerAct.ACKNOWLEDGE),
		("m", LayerAct.MESSAGE),
		("c", LayerAct.CONFIGURE),
		("s", LayerAct.START_OR_STOP),
		("p", LayerAct.PANIC),
		("escape", LayerAct.LEAVE),
	],
)
def test_each_key_chooses_its_act_and_ends_the_layer(key: str, act: LayerAct) -> None:
	layer = _armed()
	assert layer.press(key) is act
	assert layer.armed is False


def test_help_keeps_the_layer_armed_so_the_next_key_still_counts() -> None:
	layer = _armed()
	assert layer.press("h") is LayerAct.HELP
	assert layer.armed is True
	assert layer.press("a") is LayerAct.ACKNOWLEDGE
	assert layer.armed is False


@pytest.mark.parametrize("key", ["x", "shift+a", "nvda+control+shift+a", "enter", ""])
def test_any_other_key_ends_the_layer_with_an_error(key: str) -> None:
	layer = _armed()
	assert layer.press(key) is LayerAct.LEAVE_WITH_ERROR
	assert layer.armed is False


def test_keys_are_matched_whatever_their_case() -> None:
	assert _armed().press("A") is LayerAct.ACKNOWLEDGE
