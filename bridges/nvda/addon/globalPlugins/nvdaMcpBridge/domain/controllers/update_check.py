# nvdaMcpBridge domain -- UpdateCheck: whether a newer bridge is published, and installing it.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: controller; checks the release feed, keeps the last answer, and installs a verified update.
# BUILT BY: plugin.py.
# USED BY: plugin.py, after the bridge starts, and views/bridge_dialog.py.

from __future__ import annotations

import hashlib
import threading
from typing import TYPE_CHECKING, Final

from ..ports.release_feed import FeedUnavailable

if TYPE_CHECKING:
	from ..entities.release import Update
	from ..ports.addon_installer import AddonInstaller
	from ..ports.download_store import DownloadStore
	from ..ports.release_feed import ReleaseFeed

COMPONENT: Final = "nvda-bridge"
#: The platform release_manifest.py gives the .nvda-addon.
ASSET_PLATFORM: Final = "nvda"


class UpdateRefused(Exception):
	"""Nothing was installed; the message says why, in English, for the log."""


class UpdateCheck:
	"""Thread-safe: the check runs on a worker thread while the dialog reads the answer on the main one."""

	def __init__(
		self,
		feed: ReleaseFeed,
		downloads: DownloadStore,
		installer: AddonInstaller,
		*,
		version: str,
		protocol: int,
	) -> None:
		self._feed = feed
		self._downloads = downloads
		self._installer = installer
		self._version = version
		self._protocol = protocol
		self._lock = threading.Lock()
		self._checked = False
		self._failed = False
		self._update: Update | None = None
		self._announced: str | None = None

	def check(self) -> Update | None:
		"""None when this bridge is current; raises FeedUnavailable and keeps the previous answer."""
		try:
			releases = self._feed.fetch()
		except FeedUnavailable:
			with self._lock:
				self._failed = True
			raise
		update = releases.update_for(COMPONENT, self._version, self._protocol)
		with self._lock:
			self._checked, self._failed, self._update = True, False, update
		return update

	@property
	def checked(self) -> bool:
		with self._lock:
			return self._checked

	@property
	def failed(self) -> bool:
		"""Whether the last check could not read the release list."""
		with self._lock:
			return self._failed

	@property
	def update(self) -> Update | None:
		with self._lock:
			return self._update

	def unannounced(self) -> Update | None:
		"""The update the last check found, only the first time it is asked for each version."""
		with self._lock:
			if self._update is None or self._update.release.version == self._announced:
				return None
			self._announced = self._update.release.version
			return self._update

	def install(self) -> str:
		"""Downloads the update, refuses it unless its SHA-256 is the feed's, and hands it to the installer;
		returns the saved path. Raises UpdateRefused or DownloadFailed."""
		update = self.update
		if update is None:
			raise UpdateRefused("there is no update to install")
		asset = update.release.asset(ASSET_PLATFORM)
		if asset is None:
			raise UpdateRefused(f"release {update.release.version} has no add-on package")
		data = self._downloads.download(asset.url)
		digest = hashlib.sha256(data).hexdigest()
		if digest != asset.sha256.lower():
			raise UpdateRefused(
				f"{asset.file} has SHA-256 {digest}, but the release list says {asset.sha256}"
			)
		path = self._downloads.save(asset.file, data)
		self._installer.install(path)
		return path
