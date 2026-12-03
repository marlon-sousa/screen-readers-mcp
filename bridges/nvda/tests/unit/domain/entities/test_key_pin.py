# nvdaMcpBridge tests -- unit tests for the KeyPin entity, driven by the shared vectors.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import base64
from typing import Any

import pytest
from nvdaMcpBridge.domain.entities.key_pin import KeyPin
from support.tls_vectors import tls_vectors

_PINS: list[dict[str, Any]] = tls_vectors()["pins"]["vectors"]


@pytest.mark.parametrize("vector", _PINS, ids=[v["description"] for v in _PINS])
def test_the_pin_of_an_spki_is_the_vector(vector: dict[str, Any]) -> None:
	spki = base64.b64decode(vector["spkiDerBase64"])
	assert str(KeyPin.from_spki_der(spki)) == vector["pin"]


@pytest.mark.parametrize("vector", _PINS, ids=[v["description"] for v in _PINS])
def test_a_pin_matches_its_own_spki_and_no_other(vector: dict[str, Any]) -> None:
	pin = KeyPin(vector["pin"])
	spki = base64.b64decode(vector["spkiDerBase64"])
	assert pin.matches(spki)
	assert not pin.matches(spki + b"\x00")


def test_a_pin_is_forty_three_characters_after_the_prefix() -> None:
	pin = KeyPin.from_spki_der(b"any key at all")
	assert str(pin).startswith("sha256=")
	assert len(str(pin)) - len("sha256=") == 43


@pytest.mark.parametrize(
	"text",
	[
		"ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs",
		"sha1=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs",
		"sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPb",
		"sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs=",
		"sha256=ivxdlbBW4oxmZd/+TD0Az2Rkdy0GO7l15yIUWGLtPbs",
		"sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbt",
	],
)
def test_anything_but_the_canonical_form_is_refused(text: str) -> None:
	with pytest.raises(ValueError):
		KeyPin(text)
