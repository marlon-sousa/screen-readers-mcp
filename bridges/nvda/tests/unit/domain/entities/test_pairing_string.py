# nvdaMcpBridge tests -- unit tests for the PairingString entity, driven by the shared vectors.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from typing import Any

import pytest
from nvdaMcpBridge.domain.entities.key_pin import KeyPin
from nvdaMcpBridge.domain.entities.pairing_string import PairingString
from support.tls_vectors import tls_vectors

_PAIRING = tls_vectors()["pairingStrings"]
_VALID: list[dict[str, Any]] = _PAIRING["valid"]
_INVALID: list[dict[str, Any]] = _PAIRING["invalid"]

#: Every invalid vector whose endpoint is this one is wrong only in its pin.
_GOOD_PREFIX = "screenreader-pair:tls:192.168.1.20:8765#"
_GOOD_PIN = "sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs"


@pytest.mark.parametrize("vector", _VALID, ids=[v["pairingString"] for v in _VALID])
def test_formats_each_valid_vector_from_its_parts(vector: dict[str, Any]) -> None:
	pairing = PairingString(host=vector["host"], port=vector["port"], pin=KeyPin(vector["pin"]))
	assert pairing.endpoint == vector["endpoint"]
	assert str(pairing) == vector["pairingString"]


_BAD_PINS = [v for v in _INVALID if v["pairingString"].startswith(_GOOD_PREFIX)]


@pytest.mark.parametrize("vector", _BAD_PINS, ids=[v["reason"] for v in _BAD_PINS])
def test_an_invalid_vector_pin_cannot_be_made_into_a_pairing_string(vector: dict[str, Any]) -> None:
	with pytest.raises(ValueError):
		PairingString(
			host="192.168.1.20", port=8765, pin=KeyPin(vector["pairingString"][len(_GOOD_PREFIX) :])
		)


@pytest.mark.parametrize(
	("host", "port"),
	[("0.0.0.0", 8765), ("", 8765), ("192.168.1.20", 80), ("192.168.1.20", 1023), ("192.168.1.20", 65536)],
)
def test_refuses_a_host_or_port_no_server_could_dial(host: str, port: int) -> None:
	with pytest.raises(ValueError):
		PairingString(host=host, port=port, pin=KeyPin(_GOOD_PIN))


def test_all_six_pin_vectors_are_exercised() -> None:
	reasons = {v["reason"] for v in _BAD_PINS}
	assert len(reasons) == 6
