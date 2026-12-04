# nvdaMcpBridge tests -- unit tests for the FailedAttempt enumeration.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.domain.entities.failed_attempt import FailedAttempt


def test_the_kinds_are_the_four_the_person_is_told_about() -> None:
	assert {kind.value for kind in FailedAttempt} == {"wrong-password", "locked-out", "in-use", "failed"}
