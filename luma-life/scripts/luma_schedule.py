#!/usr/bin/env python3
"""Luma Schedule — Safe cross-platform weekly R&D scheduler (report + proposals only).

Zero external dependencies (Python 3.9+ stdlib only).
Never passes `--auto-apply`: scheduled runs generate the weekly dossier in
`<LUMA_LIFE_HOME>/vault/weekly/` and inbox proposals for human review.
Never uses `shell=True`.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import plistlib
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import luma_memory  # noqa: E402

LAUNCHD_LABEL = "com.luma.weekly-rd"
CRON_MARKER = "# luma-weekly-rd"
WIN_TASK_NAME = "LumaWeeklyRD"

WEEKDAY_MAP: dict[str, tuple[int, int, str]] = {
    # key -> (launchd Weekday 0=Sun..6=Sat, cron dow 0=Sun..6=Sat, schtasks day)
    "sun": (0, 0, "SUN"),
    "mon": (1, 1, "MON"),
    "tue": (2, 2, "TUE"),
    "wed": (3, 3, "WED"),
    "thu": (4, 4, "THU"),
    "fri": (5, 5, "FRI"),
    "sat": (6, 6, "SAT"),
}

_SAFE_PROJECT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$")


def _state_file() -> Path:
    return luma_memory.state_dir() / "schedule.json"


def _detect_platform(override: str = "") -> str:
    raw = (override or sys.platform).strip().lower()
    if raw.startswith("darwin"):
        return "darwin"
    if raw.startswith("win"):
        return "win32"
    return "linux"


def _validate_params(weekday: str, hour: int, minute: int, project: str) -> tuple[str, int, int, str]:
    day = (weekday or "sun").strip().lower()
    if day not in WEEKDAY_MAP:
        raise ValueError(f"Invalid weekday '{weekday}'. Choose one of: {', '.join(WEEKDAY_MAP)}.")
    h = int(hour)
    m = int(minute)
    if not (0 <= h <= 23):
        raise ValueError("Hour must be between 0 and 23.")
    if not (0 <= m <= 59):
        raise ValueError("Minute must be between 0 and 59.")
    proj = (project or "").strip()
    if proj and not _SAFE_PROJECT_RE.match(proj):
        raise ValueError("Invalid project name. Use letters, digits, hyphens, and underscores (max 48 chars).")
    return day, h, m, proj


def _scheduled_args(project: str) -> list[str]:
    cli_path = str((Path(__file__).resolve().parent / "luma_life.py").resolve())
    args = [sys.executable, cli_path, "pulse", "weekly"]
    if project:
        args.extend(["--project", project])
    # Invariant: NEVER add --auto-apply in scheduled mode.
    return args


def _plist_path(launch_dir: Path | None = None) -> Path:
    base = launch_dir if launch_dir is not None else (Path.home() / "Library" / "LaunchAgents")
    return base / f"{LAUNCHD_LABEL}.plist"


def _build_launchd_plist(day: str, hour: int, minute: int, project: str) -> bytes:
    launchd_day = WEEKDAY_MAP[day][0]
    log_dir = luma_memory.state_dir() / "logs"
    payload: dict[str, Any] = {
        "Label": LAUNCHD_LABEL,
        "ProgramArguments": _scheduled_args(project),
        "StartCalendarInterval": {
            "Weekday": launchd_day,
            "Hour": hour,
            "Minute": minute,
        },
        "StandardOutPath": str(log_dir / "weekly-rd.out.log"),
        "StandardErrorPath": str(log_dir / "weekly-rd.err.log"),
        "RunAtLoad": False,
    }
    return plistlib.dumps(payload, fmt=plistlib.FMT_XML)


def _build_cron_line(day: str, hour: int, minute: int, project: str) -> str:
    cron_dow = WEEKDAY_MAP[day][1]
    cmd = " ".join(shlex.quote(a) for a in _scheduled_args(project))
    return f"{minute} {hour} * * {cron_dow} {cmd} {CRON_MARKER}"


def _build_win_create_cmd(day: str, hour: int, minute: int, project: str) -> list[str]:
    win_day = WEEKDAY_MAP[day][2]
    args_joined = subprocess.list2cmdline(_scheduled_args(project))
    return [
        "schtasks",
        "/Create",
        "/F",
        "/SC",
        "WEEKLY",
        "/D",
        win_day,
        "/TN",
        WIN_TASK_NAME,
        "/TR",
        args_joined,
        "/ST",
        f"{hour:02d}:{minute:02d}",
    ]


def _save_state(data: dict[str, Any]) -> None:
    target = _state_file()
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp_name = tempfile.mkstemp(prefix=".sched.", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, indent=2, ensure_ascii=False))
        os.replace(tmp_name, target)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _load_state() -> dict[str, Any]:
    sf = _state_file()
    if not sf.is_file():
        return {"enabled": False, "mode": "report-only"}
    try:
        data = json.loads(sf.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"enabled": False, "mode": "report-only"}
    except (OSError, json.JSONDecodeError):
        return {"enabled": False, "mode": "report-only"}


def build_schedule_plan(
    *,
    weekday: str = "sun",
    hour: int = 20,
    minute: int = 0,
    project: str = "",
    platform_override: str = "",
    launch_dir: Path | None = None,
) -> dict[str, Any]:
    day, h, m, proj = _validate_params(weekday, hour, minute, project)
    plat = _detect_platform(platform_override)
    args = _scheduled_args(proj)

    plan: dict[str, Any] = {
        "platform": plat,
        "weekday": day,
        "hour": h,
        "minute": m,
        "project": proj,
        "mode": "report-only",
        "auto_apply": False,
        "command_args": args,
    }
    if plat == "darwin":
        pp = _plist_path(launch_dir)
        plan["artifact_path"] = str(pp)
        plan["preview"] = _build_launchd_plist(day, h, m, proj).decode("utf-8")
    elif plat == "win32":
        cmd = _build_win_create_cmd(day, h, m, proj)
        plan["artifact_path"] = WIN_TASK_NAME
        plan["preview"] = subprocess.list2cmdline(cmd)
        plan["scheduler_cmd"] = cmd
    else:
        line = _build_cron_line(day, h, m, proj)
        plan["artifact_path"] = "crontab"
        plan["preview"] = line
    return plan


def enable_schedule(
    *,
    weekday: str = "sun",
    hour: int = 20,
    minute: int = 0,
    project: str = "",
    dry_run: bool = False,
    platform_override: str = "",
    launch_dir: Path | None = None,
) -> dict[str, Any]:
    plan = build_schedule_plan(
        weekday=weekday,
        hour=hour,
        minute=minute,
        project=project,
        platform_override=platform_override,
        launch_dir=launch_dir,
    )
    if dry_run:
        return {"ok": True, "dry_run": True, **plan}

    plat = plan["platform"]
    if plat == "darwin":
        pp = Path(plan["artifact_path"])
        pp.parent.mkdir(parents=True, exist_ok=True)
        (luma_memory.state_dir() / "logs").mkdir(parents=True, exist_ok=True, mode=0o700)
        plist_bytes = _build_launchd_plist(plan["weekday"], plan["hour"], plan["minute"], plan["project"])
        fd, tmp_name = tempfile.mkstemp(prefix=".luma_plist.", suffix=".tmp", dir=str(pp.parent))
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(plist_bytes)
            os.replace(tmp_name, pp)
        finally:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
        if launch_dir is None:
            subprocess.run(["launchctl", "unload", str(pp)], check=False, capture_output=True)
            subprocess.run(["launchctl", "load", str(pp)], check=False, capture_output=True)
    elif plat == "win32":
        proc = subprocess.run(plan["scheduler_cmd"], check=False, capture_output=True, text=True)
        if proc.returncode != 0:
            return {"ok": False, "error": proc.stderr.strip() or "schtasks failed", **plan}
    else:
        existing = subprocess.run(["crontab", "-l"], check=False, capture_output=True, text=True)
        err_low = (existing.stderr or "").lower()
        if existing.returncode != 0 and "no crontab for" not in err_low:
            return {
                "ok": False,
                "error": (existing.stderr or "").strip() or "crontab -l failed; refusing to overwrite existing crontab.",
                **plan,
            }
        lines = [
            ln for ln in (existing.stdout.splitlines() if existing.returncode == 0 else [])
            if CRON_MARKER not in ln
        ]
        lines.append(plan["preview"])
        proc = subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", text=True, check=False, capture_output=True)
        if proc.returncode != 0:
            return {"ok": False, "error": proc.stderr.strip() or "crontab update failed", **plan}

    state = {
        "enabled": True,
        "platform": plat,
        "weekday": plan["weekday"],
        "hour": plan["hour"],
        "minute": plan["minute"],
        "project": plan["project"],
        "mode": "report-only",
        "artifact_path": plan["artifact_path"],
        "updated_at": dt.datetime.now().isoformat(timespec="seconds"),
    }
    _save_state(state)
    return {"ok": True, "dry_run": False, "state": state}


def disable_schedule(
    *,
    dry_run: bool = False,
    platform_override: str = "",
    launch_dir: Path | None = None,
) -> dict[str, Any]:
    plat = _detect_platform(platform_override)
    if dry_run:
        return {"ok": True, "dry_run": True, "platform": plat, "action": "disable"}

    if plat == "darwin":
        pp = _plist_path(launch_dir)
        if pp.is_file():
            if launch_dir is None:
                subprocess.run(["launchctl", "unload", str(pp)], check=False, capture_output=True)
            pp.unlink()
    elif plat == "win32":
        subprocess.run(["schtasks", "/Delete", "/F", "/TN", WIN_TASK_NAME], check=False, capture_output=True, text=True)
    else:
        existing = subprocess.run(["crontab", "-l"], check=False, capture_output=True, text=True)
        if existing.returncode == 0:
            lines = [ln for ln in existing.stdout.splitlines() if CRON_MARKER not in ln]
            subprocess.run(["crontab", "-"], input=("\n".join(lines) + "\n") if lines else "", text=True, check=False, capture_output=True)

    state = {
        "enabled": False,
        "platform": plat,
        "mode": "report-only",
        "updated_at": dt.datetime.now().isoformat(timespec="seconds"),
    }
    _save_state(state)
    return {"ok": True, "dry_run": False, "state": state}


def schedule_status(
    *,
    platform_override: str = "",
    launch_dir: Path | None = None,
) -> dict[str, Any]:
    plat = _detect_platform(platform_override)
    state = _load_state()
    artifact_exists = False
    if plat == "darwin":
        artifact_exists = _plist_path(launch_dir).is_file()
    return {
        "ok": True,
        "platform": plat,
        "enabled": bool(state.get("enabled")),
        "artifact_exists": artifact_exists,
        "mode": "report-only",
        "state": state,
    }
