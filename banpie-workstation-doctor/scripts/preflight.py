#!/usr/bin/env python3
"""Preflight checks for Banpie Workstation Doctor."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from typing import Any


HOME = os.path.expanduser("~")


def human_bytes(value: int) -> str:
    n = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit not in ("B", "KB") else f"{int(n)} {unit}"
        n /= 1024
    return f"{value} B"


def run(cmd: list[str], timeout: int = 10) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except Exception:
        return ""


def check_path(path: str) -> dict[str, Any]:
    expanded = os.path.expanduser(path)
    result: dict[str, Any] = {"path": expanded, "exists": os.path.exists(expanded)}
    if not result["exists"]:
        result["readable"] = False
        return result
    result["readable"] = os.access(expanded, os.R_OK)
    try:
        result["entries_visible"] = len(os.listdir(expanded)) if os.path.isdir(expanded) else None
    except Exception as exc:
        result["entries_visible"] = None
        result["error"] = str(exc)
    return result


def disk_info(path: str) -> dict[str, str]:
    total, used, free = shutil.disk_usage(path)
    return {"total": human_bytes(total), "used": human_bytes(used), "free": human_bytes(free)}


def mac_checks() -> dict[str, Any]:
    commands = {name: bool(shutil.which(name)) for name in ("du", "diskutil", "osascript", "open")}
    version = run(["sw_vers", "-productVersion"])
    build = run(["sw_vers", "-buildVersion"])
    return {
        "platform": "macOS",
        "version": version,
        "build": build,
        "commands": commands,
        "paths": [
            check_path("~/Library"),
            check_path("~/Library/Caches"),
            check_path("~/Library/Application Support"),
            check_path("~/Downloads"),
            check_path("/Applications"),
        ],
    }


def windows_checks() -> dict[str, Any]:
    env_paths = [
        os.environ.get("USERPROFILE", HOME),
        os.environ.get("LOCALAPPDATA", ""),
        os.environ.get("APPDATA", ""),
        os.environ.get("TEMP", ""),
        os.path.join(os.environ.get("USERPROFILE", HOME), "Downloads"),
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
    ]
    drives = []
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        root = f"{letter}:\\"
        if os.path.exists(root):
            try:
                drives.append({"name": root, **disk_info(root)})
            except Exception:
                drives.append({"name": root, "error": "disk_usage failed"})
    return {
        "platform": "Windows",
        "version": platform.platform(),
        "commands": {"explorer": True, "python": True},
        "drives": drives,
        "paths": [check_path(p) for p in env_paths if p],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check whether the workstation doctor can run.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    args = parser.parse_args()

    system = {
        "python": sys.version.split()[0],
        "executable": sys.executable,
        "home": HOME,
        "platform": sys.platform,
        "machine": platform.machine(),
        "disk": disk_info(os.path.abspath(os.sep)),
    }
    warnings: list[str] = []
    errors: list[str] = []

    if sys.version_info < (3, 9):
        errors.append("需要 Python 3.9 或更新版本。")

    if sys.platform == "darwin":
        checks = mac_checks()
        missing = [name for name, ok in checks["commands"].items() if not ok]
        if missing:
            errors.append("缺少 macOS 必需命令：" + ", ".join(missing))
    elif sys.platform.startswith("win"):
        checks = windows_checks()
        if not checks.get("drives"):
            warnings.append("没有读取到磁盘列表，后续报告可能不完整。")
    else:
        checks = {"platform": "unsupported", "paths": []}
        errors.append("当前只支持 macOS 和 Windows。")

    unreadable = [p["path"] for p in checks.get("paths", []) if p.get("exists") and not p.get("readable")]
    if unreadable:
        warnings.append("以下目录当前不可读，扫描会标注遗漏：" + "; ".join(unreadable[:5]))

    payload = {"ok": not errors, "system": system, "checks": checks, "warnings": warnings, "errors": errors}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("半撇电脑体检预检")
        print(f"- 系统: {checks.get('platform')} / Python {system['python']}")
        print(f"- 主目录: {HOME}")
        print(f"- 磁盘: 已用 {system['disk']['used']} / 总计 {system['disk']['total']}，可用 {system['disk']['free']}")
        for warning in warnings:
            print(f"- 提醒: {warning}")
        for error in errors:
            print(f"- 错误: {error}")
        if not errors:
            print("- 结果: 可以开始只读扫描。")
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
