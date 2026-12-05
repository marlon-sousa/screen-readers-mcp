# nvdaMcpBridge adapters -- JsonReleaseFeed: the project site's releases.json, decoded.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing ReleaseFeed over the Fetcher seam.
# BUILT BY: plugin.py.
# USED BY: domain/controllers/update_check.py.

from __future__ import annotations

import json
from typing import Any, Final, cast

from ..domain.entities.release import Release, ReleaseAsset
from ..domain.entities.release import ReleaseFeed as Releases
from ..domain.ports.release_feed import FeedUnavailable, ReleaseFeed
from .ports.fetcher import Fetcher, FetchFailed

FEED_URL: Final = "https://marlon-sousa.com/screen-readers-mcp/releases.json"

_SCHEMA: Final = 1


class JsonReleaseFeed(ReleaseFeed):
	def __init__(self, fetcher: Fetcher, url: str = FEED_URL) -> None:
		self._fetcher = fetcher
		self._url = url

	def fetch(self) -> Releases:
		"""Refuses a schema it does not know, since a newer one may mean something these fields do not say;
		skips a release it cannot read rather than refusing the others."""
		try:
			document: Any = json.loads(self._fetcher.fetch(self._url))
		except FetchFailed as error:
			raise FeedUnavailable(str(error)) from error
		except ValueError as error:
			raise FeedUnavailable(f"{self._url} is not a release list: {error}") from error
		if not isinstance(document, dict):
			raise FeedUnavailable(f"{self._url} is not a release list")
		feed = cast("dict[str, Any]", document)
		if feed.get("schema") != _SCHEMA:
			raise FeedUnavailable(
				f"{self._url} has schema {feed.get('schema')!r}; this bridge reads {_SCHEMA}"
			)
		components: Any = feed.get("components")
		if not isinstance(components, dict):
			raise FeedUnavailable(f"{self._url} lists no components")
		return Releases(
			{
				str(name): tuple(_releases(entries))
				for name, entries in cast("dict[Any, Any]", components).items()
			}
		)


def _releases(entries: Any) -> list[Release]:
	if not isinstance(entries, list):
		return []
	found: list[Release] = []
	for entry in cast("list[Any]", entries):
		try:
			found.append(_release(entry))
		except (KeyError, TypeError, ValueError):
			continue
	return found


def _release(entry: Any) -> Release:
	fields = _object(entry)
	listed: Any = fields.get("assets", [])
	if not isinstance(listed, list):
		raise TypeError(f"{listed!r} is not a list of assets")
	assets = [_object(asset) for asset in cast("list[Any]", listed)]
	return Release(
		version=_text(fields["version"]),
		protocol=_whole(fields["protocol"]),
		prerelease=bool(fields.get("prerelease", False)),
		notes=_text(fields.get("notes", "")),
		assets=tuple(
			ReleaseAsset(
				platform=_text(asset["platform"]),
				file=_text(asset["file"]),
				url=_text(asset["url"]),
				size=_whole(asset["size"]),
				sha256=_text(asset["sha256"]),
			)
			for asset in assets
		),
	)


def _object(value: Any) -> dict[str, Any]:
	if not isinstance(value, dict):
		raise TypeError(f"{value!r} is not an object")
	return cast("dict[str, Any]", value)


def _text(value: Any) -> str:
	if not isinstance(value, str):
		raise TypeError(f"{value!r} is not text")
	return value


def _whole(value: Any) -> int:
	if not isinstance(value, int) or isinstance(value, bool):
		raise TypeError(f"{value!r} is not a whole number")
	return value
