"""Wrapper around the Transparent Tor Proxy (ttp) CLI."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import os
from pathlib import Path
import shutil
import subprocess
import sys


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


def _extract_error(proc: subprocess.CompletedProcess[str]) -> str:
    """Return a concise single-line error from a failed process."""
    for stream in (proc.stderr, proc.stdout):
        lines = [line.strip() for line in (stream or "").splitlines() if line.strip()]
        if lines:
            return lines[-1]
    return f"Error (código {proc.returncode})"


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


def _run_privileged(args: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    """Run a command directly if root, or via pkexec otherwise."""
    cmd = args if os.geteuid() == 0 else ["pkexec", *args]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def start_tor() -> TtpResult:
    """Start a TTP session with the integrity watchdog enabled."""
    ttp_bin = find_ttp_binary()
    if not ttp_bin:
        return TtpResult(ok=False, message="No se encontró el comando 'ttp'.")

    try:
        proc = _run_privileged([ttp_bin, "start", "--watchdog"], timeout=210)
    except subprocess.TimeoutExpired:
        return TtpResult(ok=False, message="Tiempo de espera agotado al iniciar Tor.")
    except FileNotFoundError:
        return TtpResult(ok=False, message="No se encontró 'pkexec' para pedir permisos.")
    except OSError as exc:
        return TtpResult(ok=False, message=str(exc))

    # TTP exit code 0 = verified up, 3 = up (check inconclusive).
    if proc.returncode in (0, 3):
        return TtpResult(ok=True)
    if proc.returncode in (126, 127) and os.geteuid() != 0:
        return TtpResult(ok=False, cancelled=True, message="Autenticación cancelada.")
    return TtpResult(ok=False, message=_extract_error(proc))


def stop_tor() -> TtpResult:
    """Stop the active TTP session and restore networking."""
    ttp_bin = find_ttp_binary()
    if not ttp_bin:
        return TtpResult(ok=False, message="No se encontró el comando 'ttp'.")

    try:
        proc = _run_privileged([ttp_bin, "stop"], timeout=60)
    except subprocess.TimeoutExpired:
        return TtpResult(ok=False, message="Tiempo de espera agotado al detener Tor.")
    except FileNotFoundError:
        return TtpResult(ok=False, message="No se encontró 'pkexec' para pedir permisos.")
    except OSError as exc:
        return TtpResult(ok=False, message=str(exc))

    if proc.returncode == 0:
        return TtpResult(ok=True)
    if proc.returncode in (126, 127) and os.geteuid() != 0:
        return TtpResult(ok=False, cancelled=True, message="Autenticación cancelada.")
    return TtpResult(ok=False, message=_extract_error(proc))
