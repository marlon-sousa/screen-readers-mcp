# Freeze the wire contract at a release.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
#
#     uv run poe freeze-wire
#
# Copies specs/wire/v1/schema.json over baseline.json; only a release's version-bump PR runs it.

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "specs" / "wire" / "v1" / "schema.json"
BASELINE = ROOT / "specs" / "wire" / "v1" / "baseline.json"


def main() -> int:
	if BASELINE.read_bytes() == SCHEMA.read_bytes():
		print("baseline.json already matches schema.json; nothing to freeze.")
		return 0
	shutil.copyfile(SCHEMA, BASELINE)
	print(f"Froze {SCHEMA.relative_to(ROOT)} as {BASELINE.relative_to(ROOT)}; commit it with the version bump.")
	return 0


if __name__ == "__main__":
	sys.exit(main())
