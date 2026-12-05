# nvdaMcpBridge domain -- SemVer, Release and ReleaseFeed: which published release is an update.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity; the published releases of every component, and the rule that picks an update from them.
# BUILT BY: adapters/json_release_feed.py, from the project site's releases.json.
# USED BY: domain/controllers/update_check.py.

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SemVer:
	"""Semantic Versioning 2.0.0; build metadata is dropped because it takes no part in precedence."""

	major: int
	minor: int
	patch: int
	pre: tuple[str, ...] = ()

	@classmethod
	def parse(cls, text: str) -> SemVer:
		"""Raises ValueError for anything that is not MAJOR.MINOR.PATCH with an optional pre-release."""
		core = text.split("+", 1)[0]
		core, dash, pre = core.partition("-")
		parts = core.split(".")
		if len(parts) != 3:
			raise ValueError(f"{text!r} is not a version of the form MAJOR.MINOR.PATCH")
		numbers = [_number(part, text) for part in parts]
		identifiers = tuple(pre.split(".")) if dash else ()
		if any(not identifier for identifier in identifiers):
			raise ValueError(f"{text!r} has an empty pre-release identifier")
		return cls(numbers[0], numbers[1], numbers[2], identifiers)

	@property
	def prerelease(self) -> bool:
		return bool(self.pre)

	def compare(self, other: SemVer) -> int:
		"""Negative when self precedes other, zero for equal precedence, positive otherwise."""
		mine = (self.major, self.minor, self.patch)
		theirs = (other.major, other.minor, other.patch)
		if mine != theirs:
			return -1 if mine < theirs else 1
		if not self.pre or not other.pre:
			return (not self.pre) - (not other.pre)
		for a, b in zip(self.pre, other.pre, strict=False):
			order = _compare_identifier(a, b)
			if order:
				return order
		return len(self.pre) - len(other.pre)


def _number(part: str, text: str) -> int:
	if not (part.isascii() and part.isdigit()) or (len(part) > 1 and part[0] == "0"):
		raise ValueError(f"{text!r} is not a version: {part!r} is not a number without leading zeros")
	return int(part)


def _compare_identifier(a: str, b: str) -> int:
	"""Numeric identifiers compare numerically and rank below every alphanumeric one."""
	a_numeric = a.isascii() and a.isdigit()
	b_numeric = b.isascii() and b.isdigit()
	if a_numeric and b_numeric:
		return (int(a) > int(b)) - (int(a) < int(b))
	if a_numeric != b_numeric:
		return -1 if a_numeric else 1
	return (a > b) - (a < b)


@dataclass(frozen=True)
class ReleaseAsset:
	platform: str
	file: str
	url: str
	size: int
	sha256: str


@dataclass(frozen=True)
class Release:
	version: str
	protocol: int
	prerelease: bool
	notes: str
	assets: tuple[ReleaseAsset, ...] = ()

	def asset(self, platform: str) -> ReleaseAsset | None:
		return next((asset for asset in self.assets if asset.platform == platform), None)


@dataclass(frozen=True)
class Update:
	component: str
	current: str
	release: Release


@dataclass(frozen=True)
class ReleaseFeed:
	"""Keyed by component name, which is a release tag's prefix: server, nvda-bridge."""

	components: dict[str, tuple[Release, ...]] = field(default_factory=lambda: {})

	def update_for(self, component: str, running: str, protocol: int) -> Update | None:
		"""None when the running version is unreadable or nothing of the same component and protocol is
		newer; a pre-release is a candidate only when the running version is one."""
		try:
			current = SemVer.parse(running)
		except ValueError:
			return None
		best: tuple[SemVer, Release] | None = None
		for release in self.components.get(component, ()):
			try:
				version = SemVer.parse(release.version)
			except ValueError:
				continue
			if release.protocol != protocol:
				continue
			if (release.prerelease or version.prerelease) and not current.prerelease:
				continue
			if version.compare(current) <= 0 or (best is not None and version.compare(best[0]) <= 0):
				continue
			best = (version, release)
		if best is None:
			return None
		return Update(component=component, current=running, release=best[1])
