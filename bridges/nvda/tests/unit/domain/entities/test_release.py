# nvdaMcpBridge tests -- SemVer precedence and the update rule.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from itertools import pairwise

import pytest
from nvdaMcpBridge.domain.entities.release import Release, ReleaseAsset, ReleaseFeed, SemVer

_ORDERED = [
	"1.0.0-alpha",
	"1.0.0-alpha.1",
	"1.0.0-alpha.beta",
	"1.0.0-beta",
	"1.0.0-beta.2",
	"1.0.0-beta.11",
	"1.0.0-rc.1",
	"1.0.0",
	"1.0.1",
	"1.1.0",
	"2.0.0",
]


@pytest.mark.parametrize(("lower", "higher"), list(pairwise(_ORDERED)))
def test_precedence_follows_the_semver_example(lower: str, higher: str) -> None:
	assert SemVer.parse(lower).compare(SemVer.parse(higher)) < 0
	assert SemVer.parse(higher).compare(SemVer.parse(lower)) > 0


def test_build_metadata_takes_no_part_in_precedence() -> None:
	assert SemVer.parse("1.0.0+linux").compare(SemVer.parse("1.0.0")) == 0


@pytest.mark.parametrize(
	"text", ["", "1", "1.2", "1.2.3.4", "01.2.3", "1.2.x", "1.2.3-", "1.2.3-a..1", "v1.2.3"]
)
def test_malformed_versions_are_refused(text: str) -> None:
	with pytest.raises(ValueError):
		SemVer.parse(text)


def _feed(*releases: Release) -> ReleaseFeed:
	return ReleaseFeed({"nvda-bridge": releases})


def _release(version: str, *, protocol: int = 1, prerelease: bool = False) -> Release:
	return Release(version=version, protocol=protocol, prerelease=prerelease, notes=f"notes {version}")


def test_a_prerelease_user_is_offered_the_newest_release() -> None:
	feed = _feed(
		_release("0.1.0-alpha.2", prerelease=True),
		_release("0.1.0-alpha.3", prerelease=True),
		_release("0.1.0-alpha.1", prerelease=True),
	)
	update = feed.update_for("nvda-bridge", "0.1.0-alpha.1", 1)
	assert update is not None
	assert update.release.version == "0.1.0-alpha.3"
	assert update.current == "0.1.0-alpha.1"
	assert update.component == "nvda-bridge"


def test_a_stable_user_is_not_offered_a_prerelease() -> None:
	assert _feed(_release("1.1.0-beta.1", prerelease=True)).update_for("nvda-bridge", "1.0.0", 1) is None


def test_a_prerelease_user_is_offered_the_stable_release() -> None:
	update = _feed(_release("0.1.0")).update_for("nvda-bridge", "0.1.0-alpha.2", 1)
	assert update is not None and update.release.version == "0.1.0"


def test_another_protocol_is_never_offered() -> None:
	assert _feed(_release("2.0.0", protocol=2)).update_for("nvda-bridge", "1.0.0", 1) is None


def test_the_running_version_is_not_an_update() -> None:
	assert _feed(_release("1.0.0"), _release("0.9.0")).update_for("nvda-bridge", "1.0.0", 1) is None


def test_another_component_and_unreadable_versions_are_ignored() -> None:
	feed = ReleaseFeed({"server": (_release("9.0.0"),), "nvda-bridge": (_release("not a version"),)})
	assert feed.update_for("nvda-bridge", "1.0.0", 1) is None
	assert feed.update_for("nvda-bridge", "unknown", 1) is None


def test_an_asset_is_found_by_platform() -> None:
	asset = ReleaseAsset(platform="nvda", file="a.nvda-addon", url="u", size=1, sha256="0" * 64)
	release = Release(version="1.0.0", protocol=1, prerelease=False, notes="n", assets=(asset,))
	assert release.asset("nvda") is asset
	assert release.asset("windows-amd64") is None
