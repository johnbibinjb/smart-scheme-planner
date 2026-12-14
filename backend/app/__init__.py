"""SchemeWise AI backend package.

The root ``ai`` package lives beside ``backend/`` in the monorepo. Put the
repository root on ``sys.path`` here, before any ``app`` submodule is imported,
so engine services can import ``ai.*`` without each module re-implementing the
path bootstrap.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

__all__: list[str] = []
