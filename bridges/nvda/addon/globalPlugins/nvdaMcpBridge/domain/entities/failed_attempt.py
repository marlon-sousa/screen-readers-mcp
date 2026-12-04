# nvdaMcpBridge domain -- FailedAttempt: the kinds of connection the bridge turned away.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, the enumeration of failed connection attempts the person at the machine is told about.
# USED BY: adapters/authenticating_listener.py and adapters/bridge_server.py, which report one; plugin.py,
#          which logs and announces it.

from __future__ import annotations

import enum
from collections.abc import Callable


class FailedAttempt(enum.Enum):
	WRONG_PASSWORD = "wrong-password"
	LOCKED_OUT = "locked-out"
	IN_USE = "in-use"
	#: The handshake failed, or no well-formed authenticate line arrived within the deadline.
	FAILED = "failed"


#: Called with the caller's address, or LOCAL_PEER for the local endpoint, and what went wrong.
FailedAttemptReport = Callable[[str, FailedAttempt], None]
