import hashlib
import json
from pathlib import Path

import pytest
from release_manifest import ROOT, main, manifest, protocol_version, write


def test_manifest_describes_each_download_by_size_and_sha256(tmp_path: Path) -> None:
	download = tmp_path / "nvdaMcpBridge-1.0.0.nvda-addon"
	download.write_bytes(b"add-on bytes")

	content = manifest("nvda-bridge", "1.0.0", 1, [("nvda", download)])

	assert content == {
		"component": "nvda-bridge",
		"version": "1.0.0",
		"protocol": 1,
		"assets": [
			{
				"platform": "nvda",
				"file": "nvdaMcpBridge-1.0.0.nvda-addon",
				"size": 12,
				"sha256": hashlib.sha256(b"add-on bytes").hexdigest(),
			}
		],
	}


def test_manifest_refuses_a_release_with_no_downloads() -> None:
	with pytest.raises(ValueError):
		manifest("server", "1.0.0", 1, [])


def test_protocol_version_is_the_published_contract_s() -> None:
	schema = json.loads((ROOT / "specs" / "wire" / "v1" / "schema.json").read_text(encoding="utf-8"))
	assert protocol_version() == schema["protocolVersion"]


def test_main_writes_the_file(tmp_path: Path) -> None:
	download = tmp_path / "a.zip"
	download.write_bytes(b"x")
	out = tmp_path / "release.json"

	assert (
		main(["--component", "server", "--version", "2.0.0", "--out", str(out), f"windows-amd64={download}"])
		== 0
	)

	written = json.loads(out.read_text(encoding="utf-8"))
	assert written["component"] == "server"
	assert written["assets"][0]["platform"] == "windows-amd64"


def test_main_refuses_an_asset_without_a_platform(tmp_path: Path) -> None:
	with pytest.raises(SystemExit):
		main(["--component", "server", "--version", "1.0.0", "--out", str(tmp_path / "r.json"), "a.zip"])


def test_the_manifest_ends_its_lines_with_lf_on_every_host(tmp_path: Path) -> None:
	target = tmp_path / "release.json"

	write(target, {"component": "server", "version": "1.0.0"})

	assert b"\r" not in target.read_bytes()
