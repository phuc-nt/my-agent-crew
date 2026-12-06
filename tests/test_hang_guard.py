"""A test that never ends is cut off, named, and takes the run down with it."""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_a_test_that_waits_forever_is_ended_and_named(tmp_path):
    hung = tmp_path / "test_hung.py"
    hung.write_text(
        textwrap.dedent(
            """
            import asyncio

            async def test_waits_on_what_never_comes():
                await asyncio.Event().wait()
            """
        )
    )
    ran = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "conftest", "-p", "no:cacheprovider"]
        + ["-p", "asyncio", "-o", "asyncio_mode=auto", "-o", "hang_seconds=1", str(hung)],
        cwd=tmp_path,
        env={"PYTHONPATH": str(ROOT), "PATH": ""},
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert ran.returncode != 0
    assert "Timeout" in ran.stderr
    assert "test_hung.py::test_waits_on_what_never_comes ran past 1s" in ran.stderr


def test_a_test_that_ends_leaves_no_timer_behind(tmp_path):
    quick = tmp_path / "test_quick.py"
    quick.write_text(
        "import time\n\ndef test_a():\n    time.sleep(1.5)\n\ndef test_b():\n    time.sleep(1.5)\n"
    )
    ran = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "conftest", "-p", "no:cacheprovider"]
        + ["-o", "hang_seconds=2", str(quick)],
        cwd=tmp_path,
        env={"PYTHONPATH": str(ROOT), "PATH": ""},
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert ran.returncode == 0, ran.stdout + ran.stderr
