"""GEPA-based prompt optimizer for the coach plugin's command prompts.

Dev-time tool. It is never loaded by the MCP server and never runs inside a
user's Claude Code session — see optimizer/README.md for why that boundary is
the primary safety control rather than a detail of packaging.
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "0.1.0"

GEPA_PIN = "0.1.4"
"""The GEPA release this integration is written and tested against. `doctor`
compares the installed version to this and warns on drift, because the adapter
protocol is the load-bearing surface between the two projects."""
