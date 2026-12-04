# Unit tests for adapters/keyboard_layout_id.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.adapters.keyboard_layout_id import layout_id

LAYOUT_IDS = {"0001": "00020409", "0002": "00010416"}


def test_a_device_handle_names_the_layout_by_its_layout_id() -> None:
	assert layout_id(0xF0010416, LAYOUT_IDS, {}) == "00020409"


def test_a_device_handle_the_registry_does_not_list_names_nothing() -> None:
	assert layout_id(0xF0090416, LAYOUT_IDS, {}) is None


def test_a_plain_handle_names_the_language_default_layout() -> None:
	assert layout_id(0x04160416, LAYOUT_IDS, {}) == "00000416"


def test_a_substituted_language_default_names_the_substitute() -> None:
	assert layout_id(0x04160416, LAYOUT_IDS, {"00000416": "00020409"}) == "00020409"
