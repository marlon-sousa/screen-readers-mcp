"""Build the server for every released platform, archive each, and describe the release.

ROLE: release tooling; produces every server download, SHA256SUMS.txt and release.json in one directory.
USED BY: .github/workflows/release-server.yml.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

from release_manifest import ROOT, manifest, protocol_version, write

#: GOOS and GOARCH pairs; the platform name is "<goos>-<goarch>".
TARGETS: tuple[tuple[str, str], ...] = (
	("windows", "amd64"),
	("windows", "arm64"),
	("linux", "amd64"),
	("linux", "arm64"),
	("darwin", "amd64"),
	("darwin", "arm64"),
)

#: Beside the program in every archive, by their names in the archive.
EXTRAS: tuple[tuple[str, Path], ...] = (
	("README.md", ROOT / "server" / "README.md"),
	("LICENSE", ROOT / "LICENSE"),
	("COPYING.txt", ROOT / "COPYING.txt"),
)


def platform_of(goos: str, goarch: str) -> str:
	return f"{goos}-{goarch}"


def program_name(goos: str) -> str:
	return "screenreader-mcp.exe" if goos == "windows" else "screenreader-mcp"


def archive_name(version: str, goos: str, goarch: str) -> str:
	extension = "zip" if goos == "windows" else "tar.gz"
	return f"screenreader-mcp-{version}-{platform_of(goos, goarch)}.{extension}"


def program_path(goos: str, goarch: str, out: Path) -> Path:
	"""Absolute, because go build runs in server/ and would read a relative path from there."""
	return (out / platform_of(goos, goarch) / program_name(goos)).resolve()


def build(goos: str, goarch: str, out: Path) -> Path:
	program = program_path(goos, goarch, out)
	env = {**os.environ, "CGO_ENABLED": "0", "GOOS": goos, "GOARCH": goarch}
	subprocess.run(
		["go", "build", "-trimpath", "-o", str(program), "./cmd/screenreader-mcp"],
		cwd=ROOT / "server",
		env=env,
		check=True,
	)
	return program


def archive(version: str, goos: str, goarch: str, program: Path, out: Path) -> Path:
	"""The files sit at the archive's top level, so extracting over an older copy replaces it."""
	path = out / archive_name(version, goos, goarch)
	members = [(program_name(goos), program, True)] + [(name, source, False) for name, source in EXTRAS]
	if goos == "windows":
		with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
			for name, source, _ in members:
				bundle.write(source, arcname=name)
		return path
	with tarfile.open(path, "w:gz") as bundle:
		for name, source, executable in members:
			data = source.read_bytes()
			info = tarfile.TarInfo(name)
			info.size = len(data)
			info.mode = 0o755 if executable else 0o644
			info.mtime = int(source.stat().st_mtime)
			bundle.addfile(info, io.BytesIO(data))
	return path


def checksums(archives: list[Path]) -> str:
	lines = [f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}" for path in archives]
	return "\n".join(lines) + "\n"


def write_checksums(path: Path, archives: list[Path]) -> None:
	"""Writes LF on every host, because sha256sum -c on Linux and macOS cannot read CRLF."""
	path.write_text(checksums(archives), encoding="utf-8", newline="\n")


def release(version: str, out: Path) -> list[Path]:
	out.mkdir(parents=True, exist_ok=True)
	built = out / "build"
	archives: list[tuple[str, Path]] = []
	for goos, goarch in TARGETS:
		program = build(goos, goarch, built)
		archives.append((platform_of(goos, goarch), archive(version, goos, goarch, program, out)))
	paths = [path for _, path in archives]
	write_checksums(out / "SHA256SUMS.txt", paths)
	write(out / "release.json", manifest("server", version, protocol_version(), archives))
	return [*paths, out / "SHA256SUMS.txt", out / "release.json"]


def main(argv: list[str]) -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--version", required=True)
	parser.add_argument("--out", required=True, type=Path)
	args = parser.parse_args(argv)
	for path in release(args.version, args.out):
		print(path)
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
