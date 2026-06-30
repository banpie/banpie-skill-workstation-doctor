#!/usr/bin/env python3
"""Turn raw scan JSON into a first-pass cleanup analysis."""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from typing import Any


INSTALLER_EXTS = (".dmg", ".pkg", ".mpkg", ".msi", ".iso")
INSTALLER_EXE_PATTERNS = ("setup", "installer", "install", "update")
GREEN_GROUPS = {"caches", "temp", "dev_caches"}
YELLOW_GROUPS = {"downloads", "containers", "group_containers", "app_support", "appdata_local", "appdata_roaming", "agent_caches", "user_folders"}
RED_GROUPS = {"applications", "program_files", "program_files_x86"}
BROAD_GROUPS = {"home", "library", "user_profile"}


def human(kb: int) -> str:
    n = float(kb) * 1024
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"约 {n:.1f} {unit}" if unit not in ("B", "KB") else f"约 {int(n)} {unit}"
        n /= 1024
    return f"约 {kb} KB"


def parse_gb(size_text: str) -> float:
    match = re.search(r"([\d.]+)\s*(TB|GB|MB|KB)?", size_text or "", re.I)
    if not match:
        return 0.0
    value = float(match.group(1))
    unit = (match.group(2) or "GB").upper()
    if unit == "TB":
        return value * 1024
    if unit == "MB":
        return value / 1024
    if unit == "KB":
        return value / 1024 / 1024
    return value


def lower_blob(item: dict[str, Any]) -> str:
    return (item.get("name", "") + " " + item.get("path", "")).lower()


def is_download_installer(item: dict[str, Any]) -> bool:
    path = item.get("path", "")
    name = item.get("name", "").lower()
    ext = os.path.splitext(path.lower())[1]
    if ext in INSTALLER_EXTS:
        return True
    return ext == ".exe" and any(part in name for part in INSTALLER_EXE_PATTERNS)


def likely_cache(item: dict[str, Any]) -> bool:
    blob = lower_blob(item)
    tokens = (
        "cache",
        "caches",
        "cacheddata",
        "temp",
        "tmp",
        "deriveddata",
        "ms-playwright",
        "playwright",
        "pip",
        "pnpm-store",
        ".npm",
        "go-build",
        "gradle",
        ".m2",
        "nuget",
        "uv",
    )
    return any(token in blob for token in tokens)


def is_agent_state(item: dict[str, Any]) -> bool:
    blob = lower_blob(item)
    return any(token in blob for token in (".codex", ".claude", ".cursor", "codebuddy", "workbuddy"))


def classify(group: str, item: dict[str, Any]) -> tuple[str, str, str]:
    path = item.get("path", "")
    name = item.get("name", "")
    if group in BROAD_GROUPS:
        return "blue", "系统及其他", "这是汇总性目录，不直接作为清理决策。"
    if group in RED_GROUPS or path.endswith(".app"):
        return "red", "应用本体", "应用本体建议走正规卸载，不要由报告后台代删。"
    if group == "downloads" and is_download_installer(item):
        return "green", "安装包残留", "下载目录里的安装包通常可重新下载，适合移到废纸篓/回收站。"
    if group in GREEN_GROUPS or likely_cache(item):
        if is_agent_state(item) and not likely_cache({"name": name.replace(".codex", ""), "path": path.replace(".codex", "")}):
            return "yellow", "Agent 状态数据", "这里可能混有会话、配置和登录态，需要人工判断。"
        return "green", "可再生缓存", "缓存或构建产物通常可再生，适合先移到废纸篓/回收站。"
    if group in YELLOW_GROUPS:
        if is_agent_state(item):
            return "yellow", "Agent 工作数据", "Agent 工具目录可能混有缓存、会话、配置和登录态，需要打开查看。"
        if "docker" in lower_blob(item):
            return "yellow", "容器/镜像数据", "Docker 数据可能包含镜像、卷和项目状态，建议从 Docker 或工具内清理。"
        return "yellow", "应用或用户数据", "这里可能包含用户资料、离线内容或应用状态，需要人工判断。"
    return "yellow", "其他大目录", "未能自动判断为纯缓存，建议打开查看后再处理。"


def kill_processes_for(item: dict[str, Any]) -> list[str]:
    blob = lower_blob(item)
    pairs = [
        ("xcode", "Xcode"),
        ("coresimulator", "Simulator"),
        ("docker", "Docker"),
        ("chrome", "Chrome"),
        ("edge", "Edge"),
        ("playwright", "Playwright 测试任务"),
        ("npm", "Node/npm 任务"),
        ("pnpm", "Node/pnpm 任务"),
        ("gradle", "Gradle/IDE 构建任务"),
    ]
    return [label for token, label in pairs if token in blob]


def green_item(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": item["name"],
        "path": item["path"],
        "size_estimate": human(item["size_kb"]),
        "kill_processes": kill_processes_for(item),
        "trash_paths": [item["path"]],
        "commands": [
            {
                "label": "推荐处理方式",
                "cmd": "在报告页点击“移到废纸篓/回收站”。如误移，可在废纸篓/回收站恢复。",
            }
        ],
        "_size_kb": item["size_kb"],
    }


def yellow_item(item: dict[str, Any], note: str) -> dict[str, Any]:
    return {
        "name": item["name"],
        "path": item["path"],
        "size": human(item["size_kb"]),
        "content_profile": note,
        "why_manual": "这里可能包含用户资料、账号状态、项目文件或离线内容，不能按缓存一概处理。",
        "disposal": "先在报告里打开文件夹，确认内容后再决定：应用托管的数据优先去应用内清；下载资料按文件价值归档或删除；项目目录优先从包管理器或项目工具清理。",
        "risk": "不要整目录盲删，可能导致聊天记录、登录态、项目依赖或离线内容丢失。",
        "trash_paths": [],
        "open_note": "",
        "_size_kb": item["size_kb"],
    }


def red_item(item: dict[str, Any], system: dict[str, Any]) -> dict[str, Any]:
    is_windows = "windows" in (system.get("os", "").lower())
    if is_windows:
        release = "如确认不再使用，进入 Windows 设置 > 应用 > 已安装的应用，搜索该软件并卸载；不要直接删除 Program Files 里的目录。"
    else:
        release = "如确认不再使用，优先用应用自带卸载器；普通 App 可在访达定位后移到废纸篓，App Store 应用可从启动台或 App Store 管理。"
    return {
        "name": item["name"],
        "path": item["path"],
        "size": human(item["size_kb"]),
        "why_keep": "这是应用本体或核心组件，直接删除可能留下残留、破坏更新或影响权限。",
        "indirect_release": release,
        "auto_reclaim": "",
        "app_paths": [item["path"]],
        "_size_kb": item["size_kb"],
    }


def unique_rows(groups: dict[str, list[dict[str, Any]]]) -> list[tuple[str, dict[str, Any]]]:
    seen: set[str] = set()
    rows: list[tuple[str, dict[str, Any]]] = []
    for group, items in groups.items():
        for item in items:
            path = os.path.realpath(os.path.expanduser(item.get("path", "")))
            if not path or path in seen:
                continue
            seen.add(path)
            rows.append((group, item))
    rows.sort(key=lambda pair: pair[1].get("size_kb", 0), reverse=True)
    return rows


def strip_private_size(item: dict[str, Any]) -> dict[str, Any]:
    clean = dict(item)
    clean.pop("_size_kb", None)
    return clean


def build(scan: dict[str, Any]) -> dict[str, Any]:
    groups = scan.get("groups") or {}
    system = scan.get("system") or {}
    rows = unique_rows(groups)
    top5 = []
    green = []
    yellow = []
    red = []
    for group, item in rows:
        tier, typ, note = classify(group, item)
        if len(top5) < 5:
            top5.append(
                {
                    "rank": len(top5) + 1,
                    "tier": tier if tier in ("green", "yellow", "red") else "blue",
                    "size": human(item["size_kb"]),
                    "type": typ,
                    "name": item["name"],
                    "path": item["path"],
                    "note": note,
                }
            )
        if tier == "green" and len(green) < 12:
            green.append(green_item(item))
        elif tier == "yellow" and len(yellow) < 12:
            yellow.append(yellow_item(item, note))
        elif tier == "red" and len(red) < 8:
            red.append(red_item(item, system))
    green_kb = sum(item["_size_kb"] for item in green)
    yellow_kb = sum(item["_size_kb"] for item in yellow)
    red_kb = sum(item["_size_kb"] for item in red)
    largest = top5[0] if top5 else None
    overview = "没有发现超过阈值的大型清理对象，先保持现状。"
    if largest:
        overview = f"本次最大占用是 {largest['name']}（{largest['size']}），建议先看绿灯缓存，再审查黄灯大目录。"
    priority = []
    if green:
        priority.append(f"先处理绿灯缓存：合计 {human(green_kb)}，只会移到废纸篓/回收站。")
    if yellow:
        priority.append(f"再打开黄灯大目录逐项判断：合计 {human(yellow_kb)}，不要整目录盲删。")
    if red:
        priority.append("红灯只走正规卸载或系统设置，不建议手动删除目录。")
    if not priority:
        priority.append("当前没有明显可清理项；如果电脑仍然卡顿，后续应检查 CPU/RAM/进程和网络。")
    long_term = [
        "定期清理下载目录里的安装包和过期压缩包。",
        "开发者可定期检查 Node、Python、Playwright、Docker、Xcode 等缓存。",
        "如果磁盘空间正常但电脑仍然卡顿，下一步检查运行内存、CPU Top 进程、索引器和网络代理。",
    ]
    return {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "scan_seconds": scan.get("scan_seconds"),
        "system": system,
        "top5": top5,
        "green": [strip_private_size(item) for item in green],
        "yellow": [strip_private_size(item) for item in yellow],
        "red": [strip_private_size(item) for item in red],
        "denied": scan.get("denied") or [],
        "summary": {
            "overview": overview,
            "tier_stats": {"green": human(green_kb), "yellow": human(yellow_kb), "red": human(red_kb)},
            "priority": priority,
            "long_term": long_term,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a draft cleanup analysis from scan JSON.")
    parser.add_argument("scan_json")
    parser.add_argument("--out", help="Write analysis JSON to this path.")
    args = parser.parse_args()
    with open(args.scan_json, "r", encoding="utf-8") as handle:
        scan = json.load(handle)
    analysis = build(scan)
    text = json.dumps(analysis, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        print(f"分析初稿已写入: {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
