"""`shell_run`: execute a command in the agent's workspace. Every call goes through
approval unless the conversation is autonomous — the model sees stdout and stderr,
capped like any other tool output. The approval is the guard; the one boundary is the
sandbox below.

An autonomous conversation drops that guard for every command, which is too much for the
destructive shapes, so `ask_reason` names the ones that ask anyway. It is a coarse
substring match, deliberately: a soft second guard, not a security boundary. The same
match against `shell_deny_patterns` refuses a command outright and tells the model to
report back instead: an agent kept to a job has nobody to approve the step outside it.

An agent whose profile sets `shell_network: false` or `shell_write_paths` runs every
command under macOS `sandbox-exec`, writing only where its profile says, and offline too
for the former, see `shell_sandbox.py`; on Linux under `bwrap`, see `shell_bwrap.py`. Such a
command is also kept out of the folders the server keeps private (`private_paths.py`). That
is a real boundary, unlike the patterns: it holds for `$(…)` and for a script the model wrote
a moment ago. Where neither sandbox can hold the policy the command is refused rather than
run unconfined. Scheduled `command` jobs call
`run_shell` directly, unsandboxed and with the network; a person wrote those, and some
need it — which is why the sandbox keeps an agent from editing what they run."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from my_agent_crew import texts
from my_agent_crew.tools.registry import Tool, ToolError
from my_agent_crew.tools.shell_bwrap import bwrap_args, bwrap_path
from my_agent_crew.tools.shell_sandbox import SANDBOX_EXEC, sandbox_profile

SHELL_TOOL_NAME = "shell_run"
DEFAULT_TIMEOUT_S = 120
MAX_TIMEOUT_S = 900
# The CA bundle variables are trust, not secrets: where a host intercepts TLS to put a key on
# at egress (the cloud container), a command that cannot see them cannot reach that host.
CA_BUNDLE_ENV = (
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "REQUESTS_CA_BUNDLE",
    "CURL_CA_BUNDLE",
    "NODE_EXTRA_CA_CERTS",
)
PASSTHROUGH_ENV = (
    "PATH",
    "HOME",
    "LANG",
    "LC_ALL",
    "TERM",
    "TMPDIR",
    "USER",
    "SHELL",
    "TZ",
    *CA_BUNDLE_ENV,
)


def shell_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k in PASSTHROUGH_ENV}
    env.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    env.setdefault("LANG", "en_US.UTF-8")
    return env


async def run_shell(
    command: str, cwd: Path, timeout_s: float, *, confine: Sequence[str] = ()
) -> tuple[int | None, str]:
    """(exit code, combined output). A timeout kills the process and returns None.

    `confine` is the sandbox the command runs inside, the program and its arguments
    (`confinement`); the caller refuses when there is none, rather than fall open."""
    argv = [*confine, "/bin/sh", "-c", command]
    proc = await asyncio.create_subprocess_exec(
        *argv,
        cwd=str(cwd),
        env=shell_env(),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        stdin=asyncio.subprocess.DEVNULL,
    )
    try:
        raw, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        return None, ""
    return proc.returncode, raw.decode("utf-8", errors="replace")


def ask_reason(command: str, patterns: Sequence[str]) -> str | None:
    """The first pattern the command matches, or None when it matches none."""
    lowered = command.lower()
    for pattern in patterns:
        if pattern.lower() in lowered:
            return pattern
    return None


def deny_reason(arguments: dict[str, Any], patterns: Sequence[str]) -> str | None:
    """The deny pattern a `shell_run` call matches. The tool refuses it whatever the
    approval says, so the turn does not pause to offer a yes that would change nothing."""
    return ask_reason(str(arguments.get("command", "")), patterns)


def confinement(
    profile: str, write_paths: Sequence[Path], *, network: bool, private: Sequence[Path], cwd: Path
) -> list[str] | None:
    """The sandbox to run a confined command in: `sandbox-exec` with `profile` on macOS, else
    `bwrap` where it is and can hold the policy, else None."""
    if SANDBOX_EXEC.is_file():
        return [str(SANDBOX_EXEC), "-p", profile]
    if (bwrap := bwrap_path()) is None:
        return None
    args = bwrap_args(write_paths, network=network, private=private, cwd=cwd)
    return None if args is None else [str(bwrap), *args]


def _sandbox_denied(output: str) -> bool:
    """What the sandbox refused surfaces as EPERM, whichever program tried it; under bwrap a
    write outside the mounted paths meets a read-only file system."""
    lowered = output.lower()
    return "operation not permitted" in lowered or "read-only file system" in lowered


def build_shell_tool(
    cwd: Path,
    *,
    network: bool = True,
    write_paths: Sequence[Path] = (),
    deny_patterns: Sequence[str] = (),
    private: Sequence[Path] = (),
) -> Tool:
    """Sandboxed when `network` is False or `write_paths` is set: the paths are then the
    only places outside the temp directories a command may write. Offline with no paths
    leaves the workspace read-only to the shell. A sandboxed command is also kept out of
    the `private` folders; one that is not sandboxed reads whatever its user can."""
    confined = not network or bool(write_paths)
    resolved = [p.resolve() for p in write_paths]
    closed = [p.resolve() for p in private]
    sandbox = sandbox_profile(resolved, network=network, private=closed) if confined else None
    writable = ", ".join(str(p) for p in resolved) or texts.SHELL_WRITES_NOWHERE

    async def run(args: dict[str, Any]) -> str:
        command = str(args.get("command", "")).strip()
        if not command:
            raise ToolError("lệnh trống")
        if pattern := deny_reason(args, deny_patterns):
            raise ToolError(texts.SHELL_DENIED.format(pattern=pattern))
        timeout_s = min(float(args.get("timeout_s") or DEFAULT_TIMEOUT_S), MAX_TIMEOUT_S)
        if not cwd.is_dir():
            raise ToolError(texts.SHELL_NO_CWD.format(path=cwd))
        confine: list[str] = []
        if sandbox is not None:
            found = confinement(sandbox, resolved, network=network, private=closed, cwd=cwd)
            if found is None:
                raise ToolError(texts.SHELL_NO_SANDBOX)
            confine = found
        code, output = await run_shell(command, cwd, timeout_s, confine=confine)
        if code is None:
            raise ToolError(texts.SHELL_TIMEOUT.format(seconds=int(timeout_s)))
        if code != 0:
            failed = texts.SHELL_FAILED.format(code=code, output=output.strip()[-4000:])
            if sandbox is not None and _sandbox_denied(output):
                # A read refused in a private folder prints what a write refused anywhere
                # prints, so an agent that has one is told of both.
                why = texts.SHELL_PRIVATE_DENIED if closed else texts.SHELL_WRITE_DENIED
                failed += "\n\n" + why.format(paths=writable)
            raise ToolError(failed)
        return output if output.strip() else texts.SHELL_NO_OUTPUT

    return Tool(
        name=SHELL_TOOL_NAME,
        description=(
            "Chạy một lệnh shell trong thư mục làm việc của agent và trả về stdout+stderr."
            " Dùng đường dẫn tuyệt đối cho tệp ngoài thư mục làm việc. Mỗi lệnh cần người"
            " dùng duyệt trừ khi cuộc trò chuyện ở chế độ tự động."
        ),
        parameters={
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Lệnh shell (zsh/sh)."},
                "timeout_s": {
                    "type": "integer",
                    "description": f"Giây tối đa (mặc định {DEFAULT_TIMEOUT_S}).",
                },
            },
            "required": ["command"],
        },
        run=run,
        requires_approval=True,
    )
