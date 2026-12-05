import hashlib
import tarfile
import zipfile
from pathlib import Path

import pytest
from release_server import (
	TARGETS,
	archive,
	archive_name,
	checksums,
	program_name,
	program_path,
	write_checksums,
)


def test_every_platform_has_its_own_archive_name() -> None:
	names = {archive_name("1.0.0", goos, goarch) for goos, goarch in TARGETS}
	assert len(names) == len(TARGETS)
	assert "screenreader-mcp-1.0.0-windows-amd64.zip" in names
	assert "screenreader-mcp-1.0.0-linux-arm64.tar.gz" in names
	assert "screenreader-mcp-1.0.0-darwin-arm64.tar.gz" in names


def test_the_program_has_no_version_in_its_name() -> None:
	assert program_name("windows") == "screenreader-mcp.exe"
	assert program_name("linux") == "screenreader-mcp"


def test_a_windows_archive_is_a_zip_with_the_program_and_its_documents_at_the_top(tmp_path: Path) -> None:
	program = tmp_path / "screenreader-mcp.exe"
	program.write_bytes(b"program")

	path = archive("1.0.0", "windows", "amd64", program, tmp_path)

	with zipfile.ZipFile(path) as bundle:
		assert sorted(bundle.namelist()) == ["COPYING.txt", "LICENSE", "README.md", "screenreader-mcp.exe"]
		assert bundle.read("screenreader-mcp.exe") == b"program"


def test_a_unix_archive_is_a_tar_gz_whose_program_is_executable(tmp_path: Path) -> None:
	program = tmp_path / "screenreader-mcp"
	program.write_bytes(b"program")

	path = archive("1.0.0", "linux", "amd64", program, tmp_path)

	with tarfile.open(path, "r:gz") as bundle:
		members = {member.name: member for member in bundle.getmembers()}
		assert sorted(members) == ["COPYING.txt", "LICENSE", "README.md", "screenreader-mcp"]
		assert members["screenreader-mcp"].mode == 0o755
		assert members["README.md"].mode == 0o644


def test_checksums_list_each_archive_in_sha256sum_format(tmp_path: Path) -> None:
	first = tmp_path / "a.zip"
	first.write_bytes(b"a")
	second = tmp_path / "b.tar.gz"
	second.write_bytes(b"b")

	assert checksums([first, second]) == (
		f"{hashlib.sha256(b'a').hexdigest()}  a.zip\n{hashlib.sha256(b'b').hexdigest()}  b.tar.gz\n"
	)


def test_a_relative_output_directory_names_the_program_absolutely(
	tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
	monkeypatch.chdir(tmp_path)

	program = program_path("windows", "amd64", Path("server/dist/build"))

	assert program.is_absolute()
	assert program == tmp_path / "server" / "dist" / "build" / "windows-amd64" / "screenreader-mcp.exe"


def test_the_checksum_file_ends_its_lines_with_lf_on_every_host(tmp_path: Path) -> None:
	first = tmp_path / "a.zip"
	second = tmp_path / "b.tar.gz"
	first.write_bytes(b"one")
	second.write_bytes(b"two")
	target = tmp_path / "SHA256SUMS.txt"

	write_checksums(target, [first, second])

	assert b"\r" not in target.read_bytes()
	assert target.read_bytes().count(b"\n") == 2
