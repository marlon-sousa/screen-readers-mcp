# nvdaMcpBridge tests -- UpdateCheck against fake feed, downloads and installer.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import hashlib

import pytest
from fakes.addon_installer import FakeAddonInstaller
from fakes.download_store import FakeDownloadStore
from fakes.release_feed import FakeReleaseFeed
from nvdaMcpBridge.domain.controllers.update_check import UpdateCheck, UpdateRefused
from nvdaMcpBridge.domain.entities.release import Release, ReleaseAsset
from nvdaMcpBridge.domain.ports.download_store import DownloadFailed
from nvdaMcpBridge.domain.ports.release_feed import FeedUnavailable

_PACKAGE = b"the add-on package"
_URL = "https://example.org/nvdaMcpBridge-0.1.0-alpha.3.nvda-addon"


def _release(version: str = "0.1.0-alpha.3", sha256: str = hashlib.sha256(_PACKAGE).hexdigest()) -> Release:
	asset = ReleaseAsset(
		platform="nvda",
		file=f"nvdaMcpBridge-{version}.nvda-addon",
		url=_URL,
		size=len(_PACKAGE),
		sha256=sha256,
	)
	return Release(version=version, protocol=1, prerelease=True, notes="notes", assets=(asset,))


class _World:
	def __init__(self, *releases: Release, version: str = "0.1.0-alpha.2") -> None:
		self.feed = FakeReleaseFeed({"nvda-bridge": releases, "server": (_release("9.0.0"),)})
		self.downloads = FakeDownloadStore({_URL: _PACKAGE})
		self.installer = FakeAddonInstaller()
		self.check = UpdateCheck(self.feed, self.downloads, self.installer, version=version, protocol=1)


def test_a_newer_bridge_is_found_and_kept() -> None:
	world = _World(_release())
	update = world.check.check()
	assert update is not None and update.release.version == "0.1.0-alpha.3"
	assert world.check.update == update
	assert world.check.checked


def test_a_current_bridge_has_no_update() -> None:
	world = _World(_release("0.1.0-alpha.2"))
	assert world.check.check() is None
	assert world.check.checked


def test_nothing_is_known_before_a_check() -> None:
	world = _World(_release())
	assert not world.check.checked
	assert world.check.update is None
	assert world.check.unannounced() is None


def test_a_failed_check_keeps_the_previous_answer() -> None:
	world = _World(_release())
	world.check.check()
	world.feed.unavailable = "offline"
	with pytest.raises(FeedUnavailable):
		world.check.check()
	assert world.check.update is not None
	assert world.check.failed


def test_a_check_that_answers_clears_the_failure() -> None:
	world = _World(_release())
	world.feed.unavailable = "offline"
	with pytest.raises(FeedUnavailable):
		world.check.check()
	assert world.check.failed and not world.check.checked
	world.feed.unavailable = None
	world.check.check()
	assert not world.check.failed


def test_an_update_is_announced_once_per_version() -> None:
	world = _World(_release())
	world.check.check()
	assert world.check.unannounced() is not None
	world.check.check()
	assert world.check.unannounced() is None
	world.feed.releases.components["nvda-bridge"] = (_release("0.1.0-alpha.4"),)
	world.check.check()
	announced = world.check.unannounced()
	assert announced is not None and announced.release.version == "0.1.0-alpha.4"


def test_install_verifies_saves_and_hands_over() -> None:
	world = _World(_release())
	world.check.check()
	path = world.check.install()
	assert world.downloads.saved == {path: _PACKAGE}
	assert path.endswith("nvdaMcpBridge-0.1.0-alpha.3.nvda-addon")
	assert world.installer.installed == [path]


def test_a_package_that_does_not_match_its_checksum_is_refused() -> None:
	world = _World(_release(sha256="0" * 64))
	world.check.check()
	with pytest.raises(UpdateRefused, match="SHA-256"):
		world.check.install()
	assert world.downloads.saved == {}
	assert world.installer.installed == []


def test_install_without_an_update_is_refused() -> None:
	world = _World(_release("0.1.0-alpha.2"))
	world.check.check()
	with pytest.raises(UpdateRefused):
		world.check.install()


def test_a_release_without_an_add_on_package_is_refused() -> None:
	bare = Release(version="0.1.0-alpha.3", protocol=1, prerelease=True, notes="n")
	world = _World(bare)
	world.check.check()
	with pytest.raises(UpdateRefused, match="no add-on package"):
		world.check.install()


def test_a_failed_download_installs_nothing() -> None:
	world = _World(_release())
	world.downloads.files.clear()
	world.check.check()
	with pytest.raises(DownloadFailed):
		world.check.install()
	assert world.installer.installed == []
