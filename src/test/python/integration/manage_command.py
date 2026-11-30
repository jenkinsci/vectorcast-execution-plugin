"""Helpers for Manage command-line differences across VectorCAST releases."""

import subprocess
from functools import lru_cache


@lru_cache(maxsize=None)
def supports_parallel_jobs(manage):
    """Return whether this Manage CLI accepts the --jobs option."""
    result = subprocess.run(
        [manage, "--help"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        universal_newlines=True,
    )
    return "--jobs=<NUM_JOBS>" in result.stdout


def build_execute_command(manage, incremental=False):
    """Create a serial build-execute command accepted by this Manage release."""
    command = [manage, "-p", "Project", "--build-execute"]
    if supports_parallel_jobs(manage):
        command.append("--jobs=1")
    if incremental:
        command.append("--incremental")
    return command
