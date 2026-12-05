"""Tests for nowtor.ttp_client."""

from __future__ import annotations

import subprocess
from unittest.mock import patch

from nowtor.ttp_client import TorState, get_status, start_tor, stop_tor


def _cp(returncode: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


def test_get_status_inactive_from_ttp() -> None:
    with (
        patch("nowtor.ttp_client.find_ttp_binary", return_value="/usr/bin/ttp"),
        patch("nowtor.ttp_client.subprocess.run", return_value=_cp(0, stdout="Status: INACTIVE\n")),
    ):
        assert get_status() == TorState.INACTIVE


def test_get_status_active_from_ttp() -> None:
    with (
        patch("nowtor.ttp_client.find_ttp_binary", return_value="/usr/bin/ttp"),
        patch("nowtor.ttp_client.subprocess.run", return_value=_cp(0, stdout="Status: ACTIVE\n")),
    ):
        assert get_status() == TorState.ACTIVE


def test_get_status_falls_back_to_systemctl_when_ttp_needs_root() -> None:
    with (
        patch("nowtor.ttp_client.find_ttp_binary", return_value="/usr/bin/ttp"),
        patch(
            "nowtor.ttp_client.subprocess.run",
            side_effect=[_cp(1, stderr="sudo required"), _cp(0)],
        ) as mock_run,
    ):
        assert get_status() == TorState.ACTIVE
        assert mock_run.call_count == 2


def test_start_tor_uses_pkexec_and_watchdog() -> None:
    with (
        patch("nowtor.ttp_client.find_ttp_binary", return_value="/opt/venv/bin/ttp"),
        patch("nowtor.ttp_client.os.geteuid", return_value=1000),
        patch("nowtor.ttp_client.subprocess.run", return_value=_cp(0)) as mock_run,
    ):
        res = start_tor()
        assert res.ok is True
        mock_run.assert_called_once_with(
            ["pkexec", "/opt/venv/bin/ttp", "start", "--watchdog"],
            capture_output=True,
            text=True,
            timeout=210,
        )


def test_start_tor_accepts_inconclusive_exit_code_3() -> None:
    with (
        patch("nowtor.ttp_client.find_ttp_binary", return_value="/opt/venv/bin/ttp"),
        patch("nowtor.ttp_client.os.geteuid", return_value=1000),
        patch("nowtor.ttp_client.subprocess.run", return_value=_cp(3)),
    ):
        assert start_tor().ok is True


def test_stop_tor_handles_pkexec_cancel() -> None:
    with (
        patch("nowtor.ttp_client.find_ttp_binary", return_value="/opt/venv/bin/ttp"),
        patch("nowtor.ttp_client.os.geteuid", return_value=1000),
        patch("nowtor.ttp_client.subprocess.run", return_value=_cp(126)),
    ):
        res = stop_tor()
        assert res.ok is False
        assert res.cancelled is True
        assert "cancelada" in res.message.lower()
