"""Write the release.json a release carries beside its downloads.

ROLE: release tooling; describes one release of one component for the site's feed.
USED BY: scripts/release_server.py and .github/workflows/release-nvda-bridge.yml.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def protocol_version(root: Path = ROOT) -> int:
	schema = json.loads((root / "specs" / "wire" / "v1" / "schema.json").read_text(encoding="utf-8"))
	return int(schema["protocolVersion"])


def asset_entry(platform: str, path: Path) -> dict[str, object]:
	data = path.read_bytes()
	return {
		"platform": platform,
		"file": path.name,
		"size": len(data),
		"sha256": hashlib.sha256(data).hexdigest(),
	}


def manifest(
	component: str, version: str, protocol: int, assets: list[tuple[str, Path]]
) -> dict[str, object]:
	if not assets:
		raise ValueError("a release with no downloads has nothing to describe")
	return {
		"component": component,
		"version": version,
		"protocol": protocol,
		"assets": [asset_entry(platform, path) for platform, path in assets],
	}


def write(path: Path, content: dict[str, object]) -> None:
	path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n")


def _parse_asset(text: str) -> tuple[str, Path]:
	platform, separator, path = text.partition("=")
	if not separator or not platform or not path:
		raise argparse.ArgumentTypeError(f"{text!r} is not platform=path")
	return platform, Path(path)


def main(argv: list[str]) -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--component", required=True, help="the tag prefix, such as server or nvda-bridge")
	parser.add_argument("--version", required=True)
	parser.add_argument("--out", required=True, type=Path)
	parser.add_argument("assets", nargs="+", type=_parse_asset, help="platform=path, one per download")
	args = parser.parse_args(argv)
	write(args.out, manifest(args.component, args.version, protocol_version(), args.assets))
	print(f"wrote {args.out}")
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
