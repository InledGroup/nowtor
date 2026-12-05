"""Wrapper around the Transparent Tor Proxy (ttp) CLI."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


class TorState(Enum):
    """Possible states of the TTP session."""

    INACTIVE = "inactive"
    ACTIVE = "active"
    ACTIVATING = "activating"
    DEACTIVATING = "deactivating"


@dataclass(frozen=True)
class TtpResult:
    """Outcome of a TTP start or stop command."""

    ok: bool
    cancelled: bool = False
    message: str = ""


def find_ttp_binary() -> str | None:
    """Locate the `ttp` executable, preferring the current Python environment."""
    sibling = Path(sys.executable).parent / "ttp"
    if sibling.is_file() and os.access(sibling, os.X_OK):
        return str(sibling)
    return shutil.which("ttp")


def _extract_error(returncode: int, stdout: str, stderr: str) -> str:
    """Return a concise single-line error from a failed process."""
    for stream in (stderr, stdout):
        lines = [line.strip() for line in (stream or "").splitlines() if line.strip()]
        if lines:
            return lines[-1]
    return f"Error (exit code {returncode})"


def get_status() -> TorState:
    """Check whether TTP is currently active without triggering a root prompt."""
    ttp_bin = find_ttp_binary()
    if ttp_bin:
        try:
            proc = subprocess.run(
                [ttp_bin, "status"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0:
                upper = proc.stdout.upper()
                if "ACTIVE" in upper and "INACTIVE" not in upper:
                    return TorState.ACTIVE
                return TorState.INACTIVE
        except (OSError, subprocess.TimeoutExpired):
            pass

    # After a session has run once since boot, /run/ttp is root-only so `ttp status`
    # exits 1 for unprivileged users. Query systemd directly without root.
    try:
        svc = subprocess.run(
            ["systemctl", "is-active", "--quiet", "ttp-tor.service"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if svc.returncode == 0:
            return TorState.ACTIVE
    except (OSError, subprocess.TimeoutExpired):
        pass

    return TorState.INACTIVE


def _run_privileged(args: list[str], timeout: int) -> tuple[int, str, str]:
    """Run a command directly if root, or via pkexec otherwise.

    Uses temporary files instead of pipes so background daemons spawned by
    `ttp start --watchdog` cannot hold stdout/stderr open after `ttp` exits.
    """
    cmd = args if os.geteuid() == 0 else ["pkexec", *args]
    with (
        tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as out_f,
        tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as err_f,
    ):
        proc = subprocess.run(cmd, stdout=out_f, stderr=err_f, timeout=timeout)
        out_f.seek(0)
        err_f.seek(0)
        return proc.returncode, out_f.read(), err_f.read()


def start_tor() -> TtpResult:
    """Start a TTP session with the integrity watchdog enabled."""
    ttp_bin = find_ttp_binary()
    if not ttp_bin:
        return TtpResult(ok=False, message="'ttp' command not found.")

    try:
        rc, out, err = _run_privileged([ttp_bin, "start", "--watchdog"], timeout=210)
    except subprocess.TimeoutExpired:
        return TtpResult(ok=False, message="Timed out waiting for Tor to start.")
    except FileNotFoundError:
        return TtpResult(ok=False, message="'pkexec' not found for privilege elevation.")
    except OSError as exc:
        return TtpResult(ok=False, message=str(exc))

    # TTP exit code 0 = verified up, 3 = up (check inconclusive).
    if rc in (0, 3):
        return TtpResult(ok=True)
    if rc in (126, 127) and os.geteuid() != 0:
        return TtpResult(ok=False, cancelled=True, message="Authentication cancelled.")
    return TtpResult(ok=False, message=_extract_error(rc, out, err))


def stop_tor() -> TtpResult:
    """Stop the active TTP session and restore networking."""
    ttp_bin = find_ttp_binary()
    if not ttp_bin:
        return TtpResult(ok=False, message="'ttp' command not found.")

    try:
        rc, out, err = _run_privileged([ttp_bin, "stop"], timeout=60)
    except subprocess.TimeoutExpired:
        return TtpResult(ok=False, message="Timed out waiting for Tor to stop.")
    except FileNotFoundError:
        return TtpResult(ok=False, message="'pkexec' not found for privilege elevation.")
    except OSError as exc:
        return TtpResult(ok=False, message=str(exc))

    if rc == 0:
        return TtpResult(ok=True)
    if rc in (126, 127) and os.geteuid() != 0:
        return TtpResult(ok=False, cancelled=True, message="Authentication cancelled.")
    return TtpResult(ok=False, message=_extract_error(rc, out, err))
