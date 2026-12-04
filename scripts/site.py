# Install the project site's Node dependencies and run every check it has.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
#
#     uv run poe site
#
# ROLE: the one place the site's checks are started from, here and in CI.
# USED BY: `poe site`, and the `site` CI job through it.

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


def main() -> int:
	npm = shutil.which("npm")
	if npm is None:
		print("  npm is not on PATH. The site needs Node.js 22.12 or later; nothing else in the repo does.")
		return 1
	for step in (["ci", "--no-audit", "--no-fund"], ["run", "verify"]):
		print(f"  $ npm {' '.join(step)}")
		if subprocess.run([npm, *step], cwd=SITE).returncode != 0:
			return 1
	return 0


if __name__ == "__main__":
	sys.exit(main())
