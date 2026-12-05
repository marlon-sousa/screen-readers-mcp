"""ROLE: test bootstrap; puts scripts/ on the import path, as running a script does."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
