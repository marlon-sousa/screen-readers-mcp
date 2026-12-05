# nvdaMcpBridge tests -- unit tests for IniBridgeConfig against FakeConfigFile.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from datetime import date

import pytest
from fakes.config_file import FakeConfigFile
from fakes.log import FakeLog
from nvdaMcpBridge.adapters.ini_bridge_config import IniBridgeConfig
from nvdaMcpBridge.domain.entities.connection_mode import DEFAULT, ConnectionMode
from nvdaMcpBridge.domain.entities.silence_cap import DEFAULT_LIFT_AFTER, DEFAULT_WARN_AFTER
from nvdaMcpBridge.domain.ports.bridge_config import DEFAULT_QUICK_REPLIES


def _ini(mode: str = "namedPipe", auto_start: str = "false") -> str:
	return f"[nvdaMcpBridge]\nconnectionMode = {mode}\nautoStart = {auto_start}\n"


def test_defaults_when_file_does_not_exist() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(None), FakeLog())
	assert cfg.get_connection_mode() is DEFAULT
	assert cfg.get_auto_start() is False


def test_defaults_when_file_is_empty() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(""), FakeLog())
	assert cfg.get_connection_mode() is DEFAULT
	assert cfg.get_auto_start() is False


def test_reads_connection_mode() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(_ini(mode="tls")), FakeLog())
	assert cfg.get_connection_mode() is ConnectionMode.TLS


def test_reads_auto_start_true() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(_ini(auto_start="true")), FakeLog())
	assert cfg.get_auto_start() is True


def test_unrecognised_mode_falls_back_to_default() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(_ini(mode="garbage")), FakeLog())
	assert cfg.get_connection_mode() is DEFAULT


@pytest.mark.parametrize("removed", ["loopbackTcp", "remoteTcp"])
def test_a_removed_tcp_mode_falls_back_to_the_named_pipe_with_a_warning(removed: str) -> None:
	log = FakeLog()
	cfg = IniBridgeConfig(FakeConfigFile(_ini(mode=removed)), log)
	assert cfg.get_connection_mode() is ConnectionMode.NAMED_PIPE
	assert any(removed in message for message in log.warnings)


def test_writes_connection_mode() -> None:
	f = FakeConfigFile(_ini())
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_connection_mode(ConnectionMode.TLS)
	assert "connectionmode = tls" in (f.read() or "").lower()


def test_writes_auto_start() -> None:
	f = FakeConfigFile(_ini())
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_auto_start(True)
	assert "autostart = true" in (f.read() or "").lower()


def test_corrupt_file_returns_defaults() -> None:
	cfg = IniBridgeConfig(FakeConfigFile("this is not valid ini {{{"), FakeLog())
	assert cfg.get_connection_mode() is DEFAULT
	assert cfg.get_auto_start() is False


def test_round_trip_connection_mode() -> None:
	f = FakeConfigFile(None)
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_connection_mode(ConnectionMode.TLS)
	assert cfg.get_connection_mode() is ConnectionMode.TLS


def test_round_trip_auto_start() -> None:
	f = FakeConfigFile(None)
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_auto_start(True)
	assert cfg.get_auto_start() is True


# Absent, unreadable or nonsensical values all read as attended, on the shipped thresholds.


def _cap_ini(body: str) -> str:
	return f"[nvdaMcpBridge]\n{body}\n"


def test_a_machine_nobody_has_configured_is_attended() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(None), FakeLog())
	assert cfg.get_unattended() is False
	assert cfg.get_silence_warn_seconds() == DEFAULT_WARN_AFTER
	assert cfg.get_silence_lift_seconds() == DEFAULT_LIFT_AFTER


def test_reads_the_three_keys() -> None:
	cfg = IniBridgeConfig(
		FakeConfigFile(_cap_ini("unattended = true\nsilenceWarnSeconds = 20\nsilenceLiftSeconds = 40")),
		FakeLog(),
	)
	assert cfg.get_unattended() is True
	assert cfg.get_silence_warn_seconds() == 20.0
	assert cfg.get_silence_lift_seconds() == 40.0


def test_an_unreadable_unattended_value_means_attended_and_says_so() -> None:
	log = FakeLog()
	cfg = IniBridgeConfig(FakeConfigFile(_cap_ini("unattended = perhaps")), log)
	assert cfg.get_unattended() is False
	assert any("unattended" in message for message in log.warnings)


def test_an_unusable_threshold_falls_back_to_the_shipped_one() -> None:
	log = FakeLog()
	cfg = IniBridgeConfig(
		FakeConfigFile(_cap_ini("silenceWarnSeconds = soon\nsilenceLiftSeconds = -3")),
		log,
	)
	assert cfg.get_silence_warn_seconds() == DEFAULT_WARN_AFTER
	assert cfg.get_silence_lift_seconds() == DEFAULT_LIFT_AFTER
	assert len(log.warnings) == 2


def test_a_corrupt_file_leaves_the_cap_in_force() -> None:
	cfg = IniBridgeConfig(FakeConfigFile("this is not valid ini {{{"), FakeLog())
	assert cfg.get_unattended() is False
	assert cfg.get_silence_warn_seconds() == DEFAULT_WARN_AFTER
	assert cfg.get_silence_lift_seconds() == DEFAULT_LIFT_AFTER


def test_round_trip_the_cap_settings() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(None), FakeLog())
	cfg.set_unattended(True)
	cfg.set_silence_warn_seconds(30.0)
	cfg.set_silence_lift_seconds(75.0)
	assert cfg.get_unattended() is True
	assert cfg.get_silence_warn_seconds() == 30.0
	assert cfg.get_silence_lift_seconds() == 75.0


def test_writing_one_setting_leaves_the_others_alone() -> None:
	f = FakeConfigFile(None)
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_connection_mode(ConnectionMode.TLS)
	cfg.set_auto_start(True)
	cfg.set_unattended(True)
	assert cfg.get_connection_mode() is ConnectionMode.TLS
	assert cfg.get_auto_start() is True


def test_tls_settings_have_no_defaults() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(_ini()), FakeLog())
	assert cfg.get_tls_address() is None
	assert cfg.get_tls_port() is None
	assert cfg.get_password_hash() is None


def test_tls_settings_round_trip() -> None:
	f = FakeConfigFile(None)
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_tls_address("192.168.1.20")
	cfg.set_tls_port(8765)
	cfg.set_password_hash("$argon2id$v=19$m=19456,t=2,p=1$c2FsdA$aGFzaA")
	assert cfg.get_tls_address() == "192.168.1.20"
	assert cfg.get_tls_port() == 8765
	assert cfg.get_password_hash() == "$argon2id$v=19$m=19456,t=2,p=1$c2FsdA$aGFzaA"


def test_a_hash_with_a_percent_sign_is_read_back_verbatim() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(None), FakeLog())
	cfg.set_password_hash("$fake$50%off")
	assert cfg.get_password_hash() == "$fake$50%off"


def test_an_empty_tls_value_reads_as_absent() -> None:
	text = "[nvdaMcpBridge]\ntlsAddress = \ntlsPort =\npasswordHash = \n"
	cfg = IniBridgeConfig(FakeConfigFile(text), FakeLog())
	assert cfg.get_tls_address() is None
	assert cfg.get_tls_port() is None
	assert cfg.get_password_hash() is None


@pytest.mark.parametrize("raw", ["eighty", "-1", "8_765", "+8765"])
def test_an_unusable_port_reads_as_absent_with_a_warning(raw: str) -> None:
	log = FakeLog()
	cfg = IniBridgeConfig(FakeConfigFile(f"[nvdaMcpBridge]\ntlsPort = {raw}\n"), log)
	assert cfg.get_tls_port() is None
	assert any("tlsPort" in message for message in log.warnings)


def test_the_network_warning_is_unaccepted_until_a_date_is_stored() -> None:
	assert IniBridgeConfig(FakeConfigFile(_ini()), FakeLog()).get_tls_accepted_on() is None


def test_the_acceptance_date_round_trips_as_an_iso_date() -> None:
	f = FakeConfigFile(_ini())
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_tls_accepted_on(date(2026, 12, 4))
	assert "= 2026-12-04" in (f.read() or "")
	assert cfg.get_tls_accepted_on() == date(2026, 12, 4)


@pytest.mark.parametrize("raw", ["yes", "04/12/2026", "2026-13-01"])
def test_an_unusable_acceptance_date_reads_as_unaccepted_with_a_warning(raw: str) -> None:
	log = FakeLog()
	cfg = IniBridgeConfig(FakeConfigFile(f"[nvdaMcpBridge]\ntlsAcceptedOn = {raw}\n"), log)
	assert cfg.get_tls_accepted_on() is None
	assert any("tlsAcceptedOn" in message for message in log.warnings)


def test_writing_a_tls_setting_leaves_the_others_alone() -> None:
	f = FakeConfigFile(_ini(mode="tls", auto_start="true"))
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_password_hash("$fake$x")
	assert cfg.get_connection_mode() is ConnectionMode.TLS
	assert cfg.get_auto_start() is True


def test_quick_replies_default_when_none_were_stored() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(None), FakeLog())
	assert cfg.get_quick_replies() == list(DEFAULT_QUICK_REPLIES)


def test_quick_replies_default_to_the_list_the_adapter_was_given() -> None:
	cfg = IniBridgeConfig(FakeConfigFile(None), FakeLog(), ["Sim", "Não"])
	assert cfg.get_quick_replies() == ["Sim", "Não"]


def test_quick_replies_round_trip_with_any_character() -> None:
	f = FakeConfigFile(_ini())
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_quick_replies(["# not a comment", "50% done", " padded ", "", "café"])
	stored = IniBridgeConfig(f, FakeLog()).get_quick_replies()
	assert stored == ["# not a comment", "50% done", "padded", "café"]


def test_removing_every_quick_reply_is_kept_rather_than_reset_to_the_defaults() -> None:
	f = FakeConfigFile(_ini())
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_quick_replies([])
	assert cfg.get_quick_replies() == []


def test_unreadable_quick_replies_fall_back_to_the_defaults_with_a_warning() -> None:
	log = FakeLog()
	cfg = IniBridgeConfig(FakeConfigFile(_ini() + "quickReplies = {not json\n"), log)
	assert cfg.get_quick_replies() == list(DEFAULT_QUICK_REPLIES)
	assert any("quickReplies" in message for message in log.warnings)


def test_checks_for_updates_by_default() -> None:
	assert IniBridgeConfig(FakeConfigFile(None), FakeLog()).get_check_updates() is True


def test_round_trip_check_updates() -> None:
	f = FakeConfigFile(_ini())
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_check_updates(False)
	assert "checkupdates = false" in (f.read() or "")
	assert cfg.get_check_updates() is False
	assert cfg.get_auto_start() is False


def test_asks_before_sessions_by_default() -> None:
	assert IniBridgeConfig(FakeConfigFile(None), FakeLog()).get_auto_accept() is False


def test_round_trip_auto_accept_without_touching_unattended() -> None:
	f = FakeConfigFile(_ini())
	cfg = IniBridgeConfig(f, FakeLog())
	cfg.set_auto_accept(True)
	assert "autoaccept = true" in (f.read() or "")
	assert cfg.get_auto_accept() is True
	assert cfg.get_unattended() is False


def test_an_unreadable_auto_accept_asks() -> None:
	log = FakeLog()
	cfg = IniBridgeConfig(FakeConfigFile("[nvdaMcpBridge]\nautoAccept = maybe\n"), log)
	assert cfg.get_auto_accept() is False
	assert any("autoAccept" in message for message in log.warnings)


def test_an_unreadable_check_updates_keeps_checking() -> None:
	log = FakeLog()
	cfg = IniBridgeConfig(FakeConfigFile("[nvdaMcpBridge]\ncheckUpdates = sometimes\n"), log)
	assert cfg.get_check_updates() is True
