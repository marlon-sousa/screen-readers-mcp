# nvdaMcpBridge tests -- the shared TLS test vectors, read from the wire contract's directory.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: test scaffolding; loads specs/wire/v1/tls-vectors.json, which the Go tests read too.

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def tls_vectors() -> dict[str, Any]:
	for parent in Path(__file__).resolve().parents:
		candidate = parent / "specs" / "wire" / "v1" / "tls-vectors.json"
		if candidate.is_file():
			loaded: dict[str, Any] = json.loads(candidate.read_text(encoding="utf-8"))
			return loaded
	raise FileNotFoundError("specs/wire/v1/tls-vectors.json is not above this test tree")
