#!/usr/bin/env python3
"""Read-only disk scanner for Banpie Workstation Doctor.

The script collects directory sizes and system disk facts only. It never writes,
moves, deletes, chmods, or empties trash.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from typing import Any


HOME = os.path.expanduser("~")
DU_TIMEOUT = int(os.environ.get("BANPIE_WORKSTATION_DU_TIMEOUT", "30"))
DENIED_LIMIT = 80


def human(kb: int) -> str:
    n = float(kb) * 1024
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit not in ("B", "KB") else f"{int(n)} {unit}"
        n /= 1024
    return f"{kb} KB"


def run(cmd: list[str], timeout: int = 180) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def add_denied(denied: list[str], path: str) -> None:
    if len(denied) >= DENIED_LIMIT:
        return
    if path not in denied:
        denied.append(path)


def du_size_kb(path: str) -> int | None:
    out = run(["du", "-sk", path], timeout=DU_TIMEOUT)
    match = re.match(r"\s*(\d+)", out)
    return int(match.group(1)) if match else None


def chunks(values: list[str], size: int) -> list[list[str]]:
    return [values[i : i + size] for i in range(0, len(values), size)]


def du_many(paths: list[str], denied: list[str]) -> list[tuple[str, int]]:
    rows: list[tuple[str, int]] = []
    for batch in chunks(paths, 40):
        out = run(["du", "-sk", *batch], timeout=DU_TIMEOUT)
        if not out:
            for path in batch:
                add_denied(denied, path)
            continue
        seen: set[str] = set()
        for line in out.splitlines():
            match = re.match(r"\s*(\d+)\s+(.+)$", line)
            if not match:
                continue
            kb = int(match.group(1))
            path = match.group(2)
            seen.add(os.path.realpath(path))
            rows.append((path, kb))
        for path in batch:
            if os.path.realpath(path) not in seen:
                add_denied(denied, path)
    return rows


def du_children(path: str, denied: list[str], min_kb: int = 51200, limit: int = 40) -> list[dict[str, Any]]:
    if not os.path.exists(path):
        return []
    try:
        entries = sorted(os.listdir(path))
    except PermissionError:
        add_denied(denied, path)
        return []
    except OSError:
        return []
    children: list[str] = []
    for name in entries:
        if name in (".", ".."):
            continue
        child = os.path.join(path, name)
        if os.path.islink(child):
            continue
        children.append(child)
    rows: list[dict[str, Any]] = []
    for child, kb in du_many(children, denied):
        if kb >= min_kb:
            rows.append({"name": os.path.basename(child.rstrip("/")), "path": child, "size_kb": kb, "size_h": human(kb)})
    rows.sort(key=lambda row: row["size_kb"], reverse=True)
    return rows[:limit]


def dir_size_bytes(path: str) -> int:
    total = 0
    try:
        with os.scandir(path) as it:
            for entry in it:
                try:
                    if entry.is_symlink():
                        continue
                    if entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                    elif entry.is_dir(follow_symlinks=False):
                        total += dir_size_bytes(entry.path)
                except (PermissionError, OSError):
                    continue
    except (PermissionError, OSError):
        pass
    return total


def scandir_children(path: str, denied: list[str], min_kb: int = 51200, limit: int = 40) -> list[dict[str, Any]]:
    if not path or not os.path.exists(path):
        return []
    try:
        entries = sorted(os.listdir(path))
    except PermissionError:
        add_denied(denied, path)
        return []
    except OSError:
        return []
    rows: list[dict[str, Any]] = []
    for name in entries:
        child = os.path.join(path, name)
        if os.path.islink(child):
            continue
        try:
            if os.path.isfile(child):
                kb = os.path.getsize(child) // 1024
            else:
                kb = dir_size_bytes(child) // 1024
        except (PermissionError, OSError):
            add_denied(denied, child)
            continue
        if kb >= min_kb:
            rows.append({"name": name, "path": child, "size_kb": kb, "size_h": human(kb)})
    rows.sort(key=lambda row: row["size_kb"], reverse=True)
    return rows[:limit]


def size_paths(paths: list[str], denied: list[str], min_kb: int = 51200, limit: int = 80) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    existing: list[str] = []
    for raw in paths:
        path = os.path.expanduser(raw)
        if not os.path.exists(path) or os.path.islink(path):
            continue
        if sys.platform == "darwin":
            existing.append(path)
            continue
        try:
            kb = (os.path.getsize(path) if os.path.isfile(path) else dir_size_bytes(path)) // 1024
        except (PermissionError, OSError):
            add_denied(denied, path)
            continue
        if kb >= min_kb:
            rows.append({"name": os.path.basename(path.rstrip("\\/")) or path, "path": path, "size_kb": kb, "size_h": human(kb)})
    if sys.platform == "darwin":
        for path, kb in du_many(existing, denied):
            if kb >= min_kb:
                rows.append({"name": os.path.basename(path.rstrip("\\/")) or path, "path": path, "size_kb": kb, "size_h": human(kb)})
    rows.sort(key=lambda row: row["size_kb"], reverse=True)
    return rows[:limit]


MAC_TARGETS = [
    ("caches", os.path.join(HOME, "Library", "Caches"), 51200),
    ("containers", os.path.join(HOME, "Library", "Containers"), 51200),
    ("group_containers", os.path.join(HOME, "Library", "Group Containers"), 51200),
    ("app_support", os.path.join(HOME, "Library", "Application Support"), 51200),
    ("applications", "/Applications", 102400),
    ("downloads", os.path.join(HOME, "Downloads"), 51200),
]

MAC_USER_PATHS = [
    "~/Desktop",
    "~/Documents",
    "~/Movies",
    "~/Pictures",
    "~/Music",
]

MAC_DEV_CACHE_PATHS = [
    "~/Library/Caches/pip",
    "~/Library/Caches/uv",
    "~/Library/Caches/ms-playwright",
    "~/.cache",
    "~/.npm",
    "~/.pnpm-store",
    "~/.yarn",
    "~/.cargo",
    "~/.gradle",
    "~/.m2",
    "~/Library/Developer/Xcode/DerivedData",
    "~/Library/Developer/CoreSimulator",
    "~/Library/Developer/Xcode/iOS DeviceSupport",
    "~/go/pkg",
    "~/.docker",
]

MAC_AGENT_PATHS = [
    "~/.codex",
    "~/.claude",
    "~/.cursor",
    "~/Library/Application Support/Claude",
    "~/Library/Application Support/Cursor",
    "~/Library/Application Support/CodeBuddy",
    "~/Library/Application Support/WorkBuddy",
    "~/Library/Caches/Claude",
    "~/Library/Caches/Cursor",
    "~/Library/Caches/CodeBuddy",
    "~/Library/Caches/WorkBuddy",
]


def system_info_macos() -> dict[str, Any]:
    total, used, free = shutil.disk_usage("/")
    info = {
        "os": "macOS " + run(["sw_vers", "-productVersion"]).strip(),
        "build": run(["sw_vers", "-buildVersion"]).strip(),
        "arch": platform.machine(),
        "user": os.environ.get("USER", ""),
        "home": HOME,
        "disk_total": human(total // 1024),
        "disk_used": human(used // 1024),
        "disk_free": human(free // 1024),
        "disk_name": "Macintosh HD",
        "disks": [{"name": "Macintosh HD", "total": human(total // 1024), "used": human(used // 1024), "free": human(free // 1024)}],
    }
    dinfo = run(["diskutil", "info", "/"])
    fs = re.search(r"File System Personality:\s*(.+)", dinfo)
    purgeable = re.search(r"Purgeable Space:\s*([\d.,]+ \w+)", dinfo)
    info["filesystem"] = fs.group(1).strip() if fs else "APFS"
    info["purgeable"] = purgeable.group(1).strip() if purgeable else ""
    return info


def scan_macos(quick: bool, limit: int, min_kb: int) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]], list[str]]:
    denied: list[str] = []
    groups: dict[str, list[dict[str, Any]]] = {}
    targets = MAC_TARGETS
    if quick:
        targets = [target for target in MAC_TARGETS if target[0] in ("caches", "downloads")]
    for key, path, floor in targets:
        groups[key] = du_children(path, denied, min_kb=max(min_kb, floor), limit=limit)
    if not quick:
        groups["user_folders"] = size_paths(MAC_USER_PATHS, denied, min_kb=min_kb, limit=limit)
    groups["dev_caches"] = size_paths(MAC_DEV_CACHE_PATHS, denied, min_kb=min_kb, limit=limit)
    groups["agent_caches"] = size_paths(MAC_AGENT_PATHS, denied, min_kb=min_kb, limit=limit)
    return system_info_macos(), groups, denied


def list_drives_windows() -> list[dict[str, str]]:
    drives = []
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        root = f"{letter}:\\"
        if os.path.exists(root):
            try:
                total, used, free = shutil.disk_usage(root)
                drives.append({"name": root, "total": human(total // 1024), "used": human(used // 1024), "free": human(free // 1024)})
            except Exception:
                continue
    return drives


def system_info_windows() -> dict[str, Any]:
    sysdrive = os.environ.get("SystemDrive", "C:") + "\\"
    try:
        total, used, free = shutil.disk_usage(sysdrive)
        disk_total, disk_used, disk_free = human(total // 1024), human(used // 1024), human(free // 1024)
    except Exception:
        disk_total = disk_used = disk_free = "?"
    return {
        "os": platform.system() + " " + platform.release(),
        "build": platform.version(),
        "arch": os.environ.get("PROCESSOR_ARCHITECTURE", platform.machine()),
        "user": os.environ.get("USERNAME", ""),
        "home": os.environ.get("USERPROFILE", HOME),
        "filesystem": "NTFS",
        "purgeable": "",
        "disk_name": sysdrive,
        "disk_total": disk_total,
        "disk_used": disk_used,
        "disk_free": disk_free,
        "disks": list_drives_windows(),
    }


def scan_windows(quick: bool, limit: int, min_kb: int) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]], list[str]]:
    denied: list[str] = []
    profile = os.environ.get("USERPROFILE", HOME)
    local = os.environ.get("LOCALAPPDATA", os.path.join(profile, "AppData", "Local"))
    roaming = os.environ.get("APPDATA", os.path.join(profile, "AppData", "Roaming"))
    targets = [
        ("appdata_local", local, 51200),
        ("appdata_roaming", roaming, 51200),
        ("temp", os.environ.get("TEMP", os.path.join(local, "Temp")), 51200),
        ("downloads", os.path.join(profile, "Downloads"), 51200),
        ("program_files", os.environ.get("ProgramFiles", r"C:\Program Files"), 102400),
        ("program_files_x86", os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), 102400),
    ]
    if quick:
        targets = [target for target in targets if target[0] in ("temp", "downloads")]
    groups: dict[str, list[dict[str, Any]]] = {}
    for key, path, floor in targets:
        groups[key] = scandir_children(path, denied, min_kb=max(min_kb, floor), limit=limit)
    dev_paths = [
        os.path.join(profile, ".cache"),
        os.path.join(profile, ".npm"),
        os.path.join(profile, ".pnpm-store"),
        os.path.join(profile, ".gradle"),
        os.path.join(profile, ".m2"),
        os.path.join(profile, ".nuget", "packages"),
        os.path.join(profile, ".cargo"),
        os.path.join(local, "pip", "Cache"),
        os.path.join(local, "Yarn"),
        os.path.join(local, "uv"),
        os.path.join(local, "ms-playwright"),
        os.path.join(local, "go-build"),
    ]
    agent_paths = [
        os.path.join(profile, ".codex"),
        os.path.join(profile, ".claude"),
        os.path.join(profile, ".cursor"),
        os.path.join(local, "Claude"),
        os.path.join(local, "Cursor"),
        os.path.join(local, "CodeBuddy"),
        os.path.join(local, "WorkBuddy"),
    ]
    user_paths = [
        os.path.join(profile, "Desktop"),
        os.path.join(profile, "Documents"),
        os.path.join(profile, "Pictures"),
        os.path.join(profile, "Videos"),
        os.path.join(profile, "Music"),
    ]
    if not quick:
        groups["user_folders"] = size_paths(user_paths, denied, min_kb=min_kb, limit=limit)
    groups["dev_caches"] = size_paths(dev_paths, denied, min_kb=min_kb, limit=limit)
    groups["agent_caches"] = size_paths(agent_paths, denied, min_kb=min_kb, limit=limit)
    return system_info_windows(), groups, denied


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a read-only workstation storage scan.")
    parser.add_argument("--out", help="Write JSON to this file instead of stdout.")
    parser.add_argument("--quick", action="store_true", help="Scan fewer targets for smoke testing.")
    parser.add_argument("--limit", type=int, default=40, help="Max rows per group.")
    parser.add_argument("--min-mb", type=int, default=50, help="Ignore entries below this size.")
    args = parser.parse_args()

    started = time.time()
    min_kb = max(1, args.min_mb) * 1024
    if sys.platform == "darwin":
        system, groups, denied = scan_macos(args.quick, args.limit, min_kb)
    elif sys.platform.startswith("win"):
        system, groups, denied = scan_windows(args.quick, args.limit, min_kb)
    else:
        payload = {"error": "unsupported_platform", "platform": sys.platform, "message": "Only macOS and Windows are supported."}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 2
    payload = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "scan_seconds": round(time.time() - started, 1),
        "system": system,
        "groups": groups,
        "denied": denied,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        print(f"扫描结果已写入: {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
