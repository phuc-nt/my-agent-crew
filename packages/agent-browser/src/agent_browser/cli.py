"""`agent-browser mcp [--host HOST ...]`: the read tools over MCP on stdio."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence

NEEDS_MCP = "agent-browser mcp needs the MCP SDK: install agent-browser[mcp]"


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="agent-browser")
    commands = top.add_subparsers(dest="command", required=True)
    mcp = commands.add_parser("mcp", help="serve the read tools over MCP on stdio")
    mcp.add_argument(
        "--host",
        action="append",
        default=[],
        help="a host pages may be opened on (repeat for more); no other is opened",
    )
    return top


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        from agent_browser.mcp_server import serve
    except ImportError:
        print(NEEDS_MCP, file=sys.stderr)
        return 2
    asyncio.run(serve(args.host))
    return 0


if __name__ == "__main__":
    sys.exit(main())
