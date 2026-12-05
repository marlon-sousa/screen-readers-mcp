# nvdaMcpBridge adapters -- IniBridgeConfig: the BridgeConfig port backed by a
# profile-independent config.ini.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing BridgeConfig; holds every configparser decision, file IO goes to ConfigFile.
# BUILT BY: plugin.py.
# USED BY: plugin.py and views/bridge_dialog.py.

from __future__ import annotations

import configparser
import io
import json
from collections.abc import Iterable, Sequence
from datetime import date
from typing import Any, cast

from ..domain.entities.connection_mode import DEFAULT, ConnectionMode
from ..domain.entities.silence_cap import DEFAULT_LIFT_AFTER, DEFAULT_WARN_AFTER
from ..domain.ports.bridge_config import DEFAULT_QUICK_REPLIES, BridgeConfig
from ..domain.ports.log import Log
from .ports.config_file import ConfigFile

_SECTION = "nvdaMcpBridge"

_KEY_MODE = "connectionMode"
_KEY_AUTO_START = "autoStart"
_KEY_CHECK_UPDATES = "checkUpdates"
_KEY_AUTO_ACCEPT = "autoAccept"
_KEY_UNATTENDED = "unattended"
_KEY_WARN_SECONDS = "silenceWarnSeconds"
_KEY_LIFT_SECONDS = "silenceLiftSeconds"
_KEY_TLS_ADDRESS = "tlsAddress"
_KEY_TLS_PORT = "tlsPort"
_KEY_PASSWORD_HASH = "passwordHash"
_KEY_TLS_ACCEPTED_ON = "tlsAcceptedOn"
#: A JSON array of strings, so a reply may hold any character, a leading "#" included.
_KEY_QUICK_REPLIES = "quickReplies"


class IniBridgeConfig(BridgeConfig):
	def __init__(
		self, file: ConfigFile, log: Log, default_quick_replies: Sequence[str] = DEFAULT_QUICK_REPLIES
	) -> None:
		self._file = file
		self._log = log
		self._default_quick_replies = list(default_quick_replies)

	def get_connection_mode(self) -> ConnectionMode:
		parser = self._read()
		raw = parser.get(_SECTION, _KEY_MODE, fallback=DEFAULT.value)
		try:
			return ConnectionMode(raw)
		except ValueError:
			self._log.warning(
				f"nvdaMcpBridge: unrecognised connection mode {raw!r}; using default ({DEFAULT.value})"
			)
			return DEFAULT

	def set_connection_mode(self, mode: ConnectionMode) -> None:
		parser = self._read()
		self._ensure_section(parser)
		parser.set(_SECTION, _KEY_MODE, mode.value)
		self._write(parser)

	def get_auto_start(self) -> bool:
		parser = self._read()
		return parser.getboolean(_SECTION, _KEY_AUTO_START, fallback=False)

	def set_auto_start(self, value: bool) -> None:
		self._put(_KEY_AUTO_START, "true" if value else "false")

	def get_check_updates(self) -> bool:
		try:
			return self._read().getboolean(_SECTION, _KEY_CHECK_UPDATES, fallback=True)
		except ValueError:
			self._log.warning(
				f"nvdaMcpBridge: unreadable {_KEY_CHECK_UPDATES} in config.ini; checking for updates"
			)
			return True

	def set_check_updates(self, value: bool) -> None:
		self._put(_KEY_CHECK_UPDATES, "true" if value else "false")

	def get_auto_accept(self) -> bool:
		try:
			return self._read().getboolean(_SECTION, _KEY_AUTO_ACCEPT, fallback=False)
		except ValueError:
			self._log.warning(
				f"nvdaMcpBridge: unreadable {_KEY_AUTO_ACCEPT} in config.ini; asking before sessions"
			)
			return False

	def set_auto_accept(self, value: bool) -> None:
		self._put(_KEY_AUTO_ACCEPT, "true" if value else "false")

	# Every silence-cap read falls to the attended side when a value is absent or unusable: getting it
	# wrong leaves a blind user unable to hear their own computer.

	def get_unattended(self) -> bool:
		parser = self._read()
		try:
			return parser.getboolean(_SECTION, _KEY_UNATTENDED, fallback=False)
		except ValueError:
			self._log.warning(
				f"nvdaMcpBridge: unreadable {_KEY_UNATTENDED} in config.ini; "
				f"assuming this machine is attended"
			)
			return False

	def set_unattended(self, value: bool) -> None:
		self._put(_KEY_UNATTENDED, "true" if value else "false")

	def get_silence_warn_seconds(self) -> float:
		return self._positive_float(_KEY_WARN_SECONDS, DEFAULT_WARN_AFTER)

	def set_silence_warn_seconds(self, value: float) -> None:
		self._put(_KEY_WARN_SECONDS, f"{value:g}")

	def get_silence_lift_seconds(self) -> float:
		return self._positive_float(_KEY_LIFT_SECONDS, DEFAULT_LIFT_AFTER)

	def set_silence_lift_seconds(self, value: float) -> None:
		self._put(_KEY_LIFT_SECONDS, f"{value:g}")

	def get_tls_address(self) -> str | None:
		return self._optional(_KEY_TLS_ADDRESS)

	def set_tls_address(self, value: str) -> None:
		self._put(_KEY_TLS_ADDRESS, value)

	def get_tls_port(self) -> int | None:
		raw = self._optional(_KEY_TLS_PORT)
		if raw is None:
			return None
		if not (raw.isascii() and raw.isdigit()):
			self._log.warning(f"nvdaMcpBridge: unusable {_KEY_TLS_PORT}={raw!r} in config.ini; ignoring it")
			return None
		return int(raw)

	def set_tls_port(self, value: int) -> None:
		self._put(_KEY_TLS_PORT, str(value))

	def get_password_hash(self) -> str | None:
		return self._optional(_KEY_PASSWORD_HASH)

	def set_password_hash(self, value: str) -> None:
		self._put(_KEY_PASSWORD_HASH, value)

	def get_tls_accepted_on(self) -> date | None:
		raw = self._optional(_KEY_TLS_ACCEPTED_ON)
		if raw is None:
			return None
		try:
			return date.fromisoformat(raw)
		except ValueError:
			self._log.warning(
				f"nvdaMcpBridge: unusable {_KEY_TLS_ACCEPTED_ON}={raw!r} in config.ini; "
				f"the network warning will be shown again"
			)
			return None

	def set_tls_accepted_on(self, day: date) -> None:
		self._put(_KEY_TLS_ACCEPTED_ON, day.isoformat())

	def get_quick_replies(self) -> list[str]:
		raw = self._read().get(_SECTION, _KEY_QUICK_REPLIES, fallback=None)
		if raw is None:
			return list(self._default_quick_replies)
		try:
			parsed: Any = json.loads(raw)
		except ValueError:
			parsed = None
		if not isinstance(parsed, list):
			self._log.warning(
				f"nvdaMcpBridge: unusable {_KEY_QUICK_REPLIES} in config.ini; using the defaults"
			)
			return list(self._default_quick_replies)
		return _cleaned(str(item) for item in cast("list[Any]", parsed))

	def set_quick_replies(self, replies: list[str]) -> None:
		self._put(_KEY_QUICK_REPLIES, json.dumps(_cleaned(replies), ensure_ascii=False))

	def _optional(self, key: str) -> str | None:
		raw = self._read().get(_SECTION, key, fallback=None)
		if raw is None or not raw.strip():
			return None
		return raw.strip()

	def _positive_float(self, key: str, default: float) -> float:
		"""The ordering of the pair is checked by SilenceCapPolicy.from_settings, not here."""
		parser = self._read()
		raw = parser.get(_SECTION, key, fallback=None)
		if raw is None:
			return default
		try:
			value = float(raw)
		except ValueError:
			value = 0.0
		if value <= 0:
			self._log.warning(f"nvdaMcpBridge: unusable {key}={raw!r} in config.ini; using {default:g}")
			return default
		return value

	def _read(self) -> configparser.ConfigParser:
		parser = configparser.ConfigParser(interpolation=None)
		raw = self._file.read()
		if raw is not None:
			try:
				parser.read_string(raw)
			except configparser.Error:
				self._log.warning("nvdaMcpBridge: corrupt config.ini; using defaults")
		return parser

	def _put(self, key: str, value: str) -> None:
		parser = self._read()
		self._ensure_section(parser)
		parser.set(_SECTION, key, value)
		self._write(parser)

	def _ensure_section(self, parser: configparser.ConfigParser) -> None:
		if not parser.has_section(_SECTION):
			parser.add_section(_SECTION)

	def _write(self, parser: configparser.ConfigParser) -> None:
		buf = io.StringIO()
		parser.write(buf)
		self._file.write(buf.getvalue())


def _cleaned(replies: Iterable[str]) -> list[str]:
	return [reply.strip() for reply in replies if reply.strip()]
