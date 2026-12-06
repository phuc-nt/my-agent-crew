"""The package stands alone: no module of it names a harness, and importing all of it brings
none in."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "src" / "agent_browser"
HARNESS = "my_agent_crew"


def imported(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def test_no_module_imports_a_harness():
    modules = sorted(SOURCE.rglob("*.py"))
    assert len(modules) > 30
    named = {
        p.relative_to(SOURCE).as_posix(): sorted(
            m for m in imported(p) if m.split(".")[0] == HARNESS
        )
        for p in modules
    }
    assert {p: m for p, m in named.items() if m} == {}


def test_importing_every_module_brings_no_harness_in():
    names = [
        "agent_browser." + p.relative_to(SOURCE).with_suffix("").as_posix().replace("/", ".")
        for p in sorted(SOURCE.rglob("*.py"))
        if p.name != "__init__.py"
    ]
    probe = (
        "import importlib, sys\n"
        f"for name in {names!r}:\n"
        "    importlib.import_module(name)\n"
        f"print(sorted(m for m in sys.modules if m.split('.')[0] == {HARNESS!r}))\n"
    )
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
