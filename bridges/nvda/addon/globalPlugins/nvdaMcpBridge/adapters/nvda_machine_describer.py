# nvdaMcpBridge adapters -- NvdaMachineDescriber: the Windows version, NVDA's language and the layout.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing MachineDescriber.
# BUILT BY: plugin.py.
# USED BY: HelloHandler.
# The layout is the focused window's, named as NVDAHelper.nvdaControllerInternal_inputLangChangeNotify
# names it in NVDA 2026.1 when the user switches layouts.

from __future__ import annotations

import languageHandler
import NVDAHelper
import winVersion
from keyboardHandler import getInputHkl
from logHandler import log

from .. import protocol
from ..domain.ports.machine_describer import MachineDescriber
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


def _keyboard_layout() -> str:
	hkl = getInputHkl()
	if not hkl:
		return ""
	codes = [hex(hkl)[2:].upper().rjust(8, "0")[-8:]]
	for code in list(codes):
		codes.append(code[4:].rjust(8, "0"))
		if code[0] < "D":
			codes.append(code[0:4].rjust(8, "0"))
	for code in codes:
		name = NVDAHelper._lookupKeyboardLayoutNameWithHexString(code)
		if name:
			return name
	return ""
