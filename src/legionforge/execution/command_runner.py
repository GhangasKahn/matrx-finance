from __future__ import annotations

import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class CommandResult:
    command: str
    returncode: int
    stdout: str
    stderr: str


class CommandRunner:
    """Runs all shell commands via bin/x when available, preserving a ticket trail."""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root
        self.wrapper = repo_root / "bin" / "x"

    def run(self, command: str, check: bool = True) -> CommandResult:
        if self.wrapper.exists():
            wrapped = [str(self.wrapper), command]
        else:
            wrapped = ["bash", "-lc", command]
        proc = subprocess.run(
            wrapped,
            cwd=self.repo_root,
            text=True,
            capture_output=True,
            check=False,
        )
        result = CommandResult(
            command=command,
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
        )
        if check and proc.returncode != 0:
            quoted = shlex.quote(command)
            raise RuntimeError(f"command failed ({proc.returncode}): {quoted}\n{proc.stderr}")
        return result
