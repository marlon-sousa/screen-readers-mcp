# nvdaMcpBridge adapters -- the keyboard layout id behind a Windows input locale handle.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: the pure handle-to-layout resolution behind NvdaMachineDescriber.
# USED BY: adapters/nvda_machine_describer.py.

from __future__ import annotations


def layout_id(hkl: int, layout_ids: dict[str, str], substitutes: dict[str, str]) -> str | None:
	"""The layout id, such as ``00020409``, that names the layout in the registry's Keyboard Layouts.

	``layout_ids`` maps each layout's ``Layout Id`` value to its layout id, and ``substitutes`` is
	``HKCU\\Keyboard Layout\\Substitutes``. None means the handle names a layout the registry does not list.

	Measured on Windows 11 26H2: Portuguese (Brazil) with the US International layout is ``F0010416``,
	whose high word ``F001`` is that layout's ``Layout Id``; the low word is the language, which names
	a different layout.
	"""
	device = (hkl >> 16) & 0xFFFF
	if device & 0xF000 == 0xF000:
		return layout_ids.get(f"{device & 0x0FFF:04X}")
	base = f"{device:08X}"
	return substitutes.get(base, base)
