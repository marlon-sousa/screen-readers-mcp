# nvdaMcpBridge tests -- JsonReleaseFeed against FakeFetcher.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import json
from typing import Any

import pytest
from fakes.fetcher import FakeFetcher
from nvdaMcpBridge.adapters.json_release_feed import FEED_URL, JsonReleaseFeed
from nvdaMcpBridge.domain.ports.release_feed import FeedUnavailable

_ASSET = {
	"platform": "nvda",
	"file": "nvdaMcpBridge-0.1.0-alpha.2.nvda-addon",
	"url": "https://example.org/a.nvda-addon",
	"size": 120000,
	"sha256": "ab" * 32,
}


def _feed_from(document: Any) -> JsonReleaseFeed:
	return JsonReleaseFeed(FakeFetcher({FEED_URL: json.dumps(document).encode()}))


def test_the_feed_is_decoded_into_releases() -> None:
	release = {
		"version": "0.1.0-alpha.2",
		"tag": "nvda-bridge-v0.1.0-alpha.2",
		"protocol": 1,
		"prerelease": True,
		"notes": "https://example.org/notes",
		"assets": [_ASSET],
		"future": 7,
	}
	feed = _feed_from({"schema": 1, "components": {"nvda-bridge": [release], "server": []}}).fetch()
	(decoded,) = feed.components["nvda-bridge"]
	assert decoded.version == "0.1.0-alpha.2"
	assert decoded.prerelease
	assert decoded.notes == "https://example.org/notes"
	asset = decoded.asset("nvda")
	assert asset is not None and asset.size == 120000 and asset.sha256 == "ab" * 32
	assert feed.components["server"] == ()


def test_a_release_it_cannot_read_is_skipped() -> None:
	good = {"version": "1.0.0", "protocol": 1}
	feed = _feed_from({"schema": 1, "components": {"nvda-bridge": [{"version": 3}, good, "x"]}}).fetch()
	assert [release.version for release in feed.components["nvda-bridge"]] == ["1.0.0"]


@pytest.mark.parametrize(
	"document",
	[{"schema": 2, "components": {}}, {"components": {}}, {"schema": 1}, [], "releases"],
)
def test_a_list_it_does_not_understand_is_refused(document: Any) -> None:
	with pytest.raises(FeedUnavailable):
		_feed_from(document).fetch()


def test_text_that_is_not_json_is_refused() -> None:
	with pytest.raises(FeedUnavailable):
		JsonReleaseFeed(FakeFetcher({FEED_URL: b"<html>"})).fetch()


def test_an_unreachable_list_is_unavailable() -> None:
	with pytest.raises(FeedUnavailable, match="404"):
		JsonReleaseFeed(FakeFetcher()).fetch()
