"""Every test, of the engine and of its packages, ends in a bounded time.

A test that waits on something that never comes (an event a broken child never sets, a
lock no one frees) would hold the whole run up with nothing to show for it. Past
`hang_seconds` the stack of every thread is written out and the run ends there, so a
hang names its test instead of lasting until someone kills it."""

from __future__ import annotations

import faulthandler
import os
import sys
import threading
from collections.abc import Iterator

import pytest

HANG_SECONDS = 180.0
LOCKED_GRACE = 30.0


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addini("hang_seconds", "seconds one test may run before the run is ended")


def pytest_configure(config: pytest.Config) -> None:
    # A test's own stderr is captured and lost with the process: the stack goes to the
    # terminal's, kept aside before any test runs.
    config.hang_file = os.fdopen(os.dup(sys.stderr.fileno()), "w")


def pytest_unconfigure(config: pytest.Config) -> None:
    config.hang_file.close()


@pytest.fixture(autouse=True)
def bounded(request: pytest.FixtureRequest) -> Iterator[None]:
    """The stack of a test that awaits shows the event loop, not the test: its name is
    written first. A test that holds on to the interpreter lets no timer run, and is
    ended a little later by `faulthandler` alone."""
    seconds = float(request.config.getini("hang_seconds") or HANG_SECONDS)
    out = request.config.hang_file

    def end() -> None:
        out.write(f"\nTimeout: {request.node.nodeid} ran past {seconds:g}s\n")
        out.flush()
        faulthandler.dump_traceback(out, all_threads=True)
        os._exit(1)

    timer = threading.Timer(seconds, end)
    timer.daemon = True
    timer.start()
    faulthandler.dump_traceback_later(seconds + LOCKED_GRACE, exit=True, file=out)
    yield
    timer.cancel()
    faulthandler.cancel_dump_traceback_later()
