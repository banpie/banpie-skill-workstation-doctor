#!/usr/bin/env python3
"""Collect CPU/memory process signals and merge them into analysis JSON."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from typing import Any


PROTECTED_NAMES = {
    "kernel_task",
    "launchd",
    "WindowServer",
    "loginwindow",
    "Finder",
    "SystemUIServer",
    "Dock",
    "cfprefsd",
    "mds",
    "mdworker",
    "airportd",
    "trustd",
    "securityd",
}

AGENT_TOKENS = ("codex", "claude", "cursor", "codebuddy", "workbuddy", "openclaw")
LOW_RISK_TOKENS = (
    "node_modules",
    "vite",
    "webpack",
    "next dev",
    "playwright",
    "pytest",
    "uvicorn",
    "npm run",
    "pnpm",
    "yarn",
    "bun",
    "go test",
)


def run(cmd: list[str], timeout: int = 10) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def mb_from_rss_kb(value: str) -> float:
    try:
        return round(float(value) / 1024, 1)
    except Exception:
        return 0.0


def proc_name(command: str) -> str:
    parts = command.split()
    return os.path.basename(parts[0]) if parts else "unknown"


def classify_process(proc: dict[str, Any], own_pids: set[int]) -> dict[str, Any]:
    name = proc["name"]
    command = proc.get("command", "")
    blob = f"{name} {command}".lower()
    is_protected = proc["pid"] in own_pids or name in PROTECTED_NAMES or proc["pid"] <= 1
    is_agent = any(token in blob for token in AGENT_TOKENS)
    is_low_risk = any(token in blob for token in LOW_RISK_TOKENS)
    high_cpu = proc["cpu_percent"] >= 40
    high_mem = proc["rss_mb"] >= 2048

    if is_protected:
        return {
            "level": "red",
            "can_terminate": False,
            "reason": "系统或当前体检进程，不建议终止。",
            "suggestion": "保持运行；如持续异常，重启电脑或查看系统更新。",
        }
    if is_agent:
        return {
            "level": "yellow",
            "can_terminate": False,
            "reason": "这是 Agent / 编辑器相关进程，可能保存会话或正在处理任务。",
            "suggestion": "先在应用里停止当前任务或重启对应 Agent，不建议直接 kill。",
        }
    if is_low_risk and (high_cpu or high_mem):
        return {
            "level": "green",
            "can_terminate": True,
            "reason": "看起来像开发/测试/构建临时进程，且当前占用偏高。",
            "suggestion": "确认不是正在跑的重要任务后，可以在报告里终止。",
        }
    if high_cpu or high_mem:
        return {
            "level": "yellow",
            "can_terminate": False,
            "reason": "占用偏高，但无法确认终止后是否安全。",
            "suggestion": "优先切回对应应用正常退出，或打开活动监视器进一步确认。",
        }
    return {
        "level": "blue",
        "can_terminate": False,
        "reason": "当前只是观察项。",
        "suggestion": "无需处理。",
    }


def own_process_tree() -> set[int]:
    own = {os.getpid(), os.getppid()}
    return own


def scan_macos(limit: int) -> dict[str, Any]:
    out = run(["ps", "-axo", "pid=,ppid=,pcpu=,pmem=,rss=,command="], timeout=15)
    processes = []
    own_pids = own_process_tree()
    for line in out.splitlines():
        parts = line.strip().split(None, 5)
        if len(parts) < 6:
            continue
        pid_s, ppid_s, cpu_s, mem_s, rss_s, args = parts
        try:
            proc = {
                "pid": int(pid_s),
                "ppid": int(ppid_s),
                "cpu_percent": round(float(cpu_s), 1),
                "mem_percent": round(float(mem_s), 1),
                "rss_mb": mb_from_rss_kb(rss_s),
                "name": proc_name(args),
                "command": args[:500],
            }
        except ValueError:
            continue
        proc.update(classify_process(proc, own_pids))
        processes.append(proc)
    cpu_top = sorted(processes, key=lambda item: item["cpu_percent"], reverse=True)[:limit]
    mem_top = sorted(processes, key=lambda item: item["rss_mb"], reverse=True)[:limit]
    agent = [p for p in processes if any(token in f"{p['name']} {p['command']}".lower() for token in AGENT_TOKENS)]
    agent = sorted(agent, key=lambda item: (item["cpu_percent"], item["rss_mb"]), reverse=True)[:limit]
    return build_performance("macOS", cpu_top, mem_top, agent)


def scan_windows(limit: int) -> dict[str, Any]:
    ps = (
        "Get-Process | Sort-Object CPU -Descending | Select-Object -First "
        f"{limit * 3} Id,ProcessName,CPU,WorkingSet64,Path | ConvertTo-Json -Depth 2"
    )
    out = run(["powershell", "-NoProfile", "-Command", ps], timeout=20)
    rows: list[dict[str, Any]]
    try:
        parsed = json.loads(out) if out.strip() else []
        rows = parsed if isinstance(parsed, list) else [parsed]
    except Exception:
        rows = []
    processes = []
    own_pids = own_process_tree()
    for row in rows:
        proc = {
            "pid": int(row.get("Id") or 0),
            "ppid": 0,
            "cpu_percent": 0.0,
            "mem_percent": 0.0,
            "rss_mb": round((float(row.get("WorkingSet64") or 0) / 1024 / 1024), 1),
            "name": row.get("ProcessName") or "unknown",
            "command": row.get("Path") or row.get("ProcessName") or "",
        }
        proc.update(classify_process(proc, own_pids))
        processes.append(proc)
    cpu_top = processes[:limit]
    mem_top = sorted(processes, key=lambda item: item["rss_mb"], reverse=True)[:limit]
    agent = [p for p in processes if any(token in f"{p['name']} {p['command']}".lower() for token in AGENT_TOKENS)]
    return build_performance("Windows", cpu_top, mem_top, agent[:limit])


def build_performance(platform_name: str, cpu_top: list[dict[str, Any]], mem_top: list[dict[str, Any]], agent: list[dict[str, Any]]) -> dict[str, Any]:
    hot_cpu = [p for p in cpu_top if p["cpu_percent"] >= 30]
    hot_mem = [p for p in mem_top if p["rss_mb"] >= 2048]
    terminable = {p["pid"] for p in cpu_top + mem_top if p.get("can_terminate")}
    if hot_cpu or hot_mem:
        overview = "发现部分进程 CPU 或内存占用偏高，建议先看卡顿体检区块。"
    else:
        overview = "未发现明显 CPU 或内存高占用进程；如果仍然卡，下一步看网络、同步盘、浏览器标签页或模型服务。"
    return {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "platform": platform_name,
        "overview": overview,
        "cpu_top": cpu_top,
        "memory_top": mem_top,
        "agent_processes": agent,
        "terminable_pids": sorted(terminable),
        "notes": [
            "进程体检是瞬时快照，适合判断当前是否有明显高占用。",
            "系统进程、Agent 主进程和无法确认安全的应用默认不给终止按钮。",
            "终止进程可能丢失未保存工作；优先在应用内正常退出。",
        ],
    }


def merge_analysis(analysis_path: str, performance: dict[str, Any]) -> None:
    with open(analysis_path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    data["performance"] = performance
    summary = data.setdefault("summary", {})
    long_term = summary.setdefault("long_term", [])
    if performance.get("overview") and performance["overview"] not in long_term:
        long_term.insert(0, performance["overview"])
    with open(analysis_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect process performance signals.")
    parser.add_argument("--out", help="Write performance JSON to this file.")
    parser.add_argument("--merge-analysis", help="Merge performance into an existing analysis JSON.")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()

    if sys.platform == "darwin":
        performance = scan_macos(args.limit)
    elif sys.platform.startswith("win"):
        performance = scan_windows(args.limit)
    else:
        performance = build_performance(sys.platform, [], [], [])
        performance["overview"] = "当前平台暂不支持进程体检。"
    if args.merge_analysis:
        merge_analysis(args.merge_analysis, performance)
        print(f"进程体检已合并: {args.merge_analysis}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(performance, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        print(f"进程体检已写入: {args.out}")
    if not args.merge_analysis and not args.out:
        print(json.dumps(performance, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
