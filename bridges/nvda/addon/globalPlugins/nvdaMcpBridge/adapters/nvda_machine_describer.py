# nvdaMcpBridge adapters -- NvdaMachineDescriber: the Windows version, NVDA's language and the layout.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing MachineDescriber.
# BUILT BY: plugin.py.
# USED BY: HelloHandler.

from __future__ import annotations

import winreg

import languageHandler
import NVDAHelper
import winVersion
from keyboardHandler import getInputHkl
from logHandler import log

from .. import protocol
from ..domain.ports.machine_describer import MachineDescriber
from .keyboard_layout_id import layout_id
from .nvda_main_thread import run_on_main


class NvdaMachineDescriber(MachineDescriber):
	def describe(self) -> protocol.MachineInfo:
		return protocol.MachineInfo(
			platform=protocol.Platform.WINDOWS,
			platformVersion=_guarded(_platform_version),
			language=_guarded(languageHandler.getLanguage),
			keyboardLayout=_guarded(lambda: run_on_main(_keyboard_layout, block=True) or ""),
		)


def _guarded(read) -> str:
	try:
		return str(read())
	except Exception:
		log.debugWarning("nvdaMcpBridge: could not describe the machine", exc_info=True)
		return ""


def _platform_version() -> str:
	version = winVersion.getWinVer()
	return f"{version.releaseName} ({version.major}.{version.minor}.{version.build}.{version.revision})"


_LAYOUTS = r"SYSTEM\CurrentControlSet\Control\Keyboard Layouts"


def _keyboard_layout() -> str:
	hkl = getInputHkl()
	if not hkl:
		return ""
	found = layout_id(hkl, _layout_ids(), _values(winreg.HKEY_CURRENT_USER, r"Keyboard Layout\Substitutes"))
	if found is None:
		return ""
	return NVDAHelper._lookupKeyboardLayoutNameWithHexString(found) or ""


def _layout_ids() -> dict[str, str]:
	ids: dict[str, str] = {}
	with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _LAYOUTS) as layouts:
		index = 0
		while True:
			try:
				name = winreg.EnumKey(layouts, index)
			except OSError:
				return ids
			index += 1
			try:
				with winreg.OpenKey(layouts, name) as layout:
					ids[str(winreg.QueryValueEx(layout, "Layout Id")[0]).upper()] = name.upper()
			except OSError:
				continue


def _values(root: int, path: str) -> dict[str, str]:
	values: dict[str, str] = {}
	try:
		with winreg.OpenKey(root, path) as key:
			index = 0
			while True:
				try:
					name, value, _ = winreg.EnumValue(key, index)
				except OSError:
					return values
				values[name.upper()] = str(value).upper()
				index += 1
	except OSError:
		return values
