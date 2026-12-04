# nvdaMcpBridge domain -- BlockedAddress: one address refused until a person unblocks it.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, the record of one blocked address; pure.
# BUILT BY: domain/entities/auth_lockout.py, and the BlockedAddressStore implementations when loading.
# USED BY: domain/controllers/address_blocks.py, the BlockedAddressStore port and the Unblock dialog.

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BlockedAddress:
	"""Both times are wall-clock epoch seconds; ``last_attempt`` includes the refused attempts."""

	address: str
	blocked_at: float
	last_attempt: float
