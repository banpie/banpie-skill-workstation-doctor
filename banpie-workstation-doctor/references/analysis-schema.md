# Analysis JSON Schema

`scripts/draft_analysis.py` 会生成此结构，Agent 可以在证据充分时微调文案和分级。

```json
{
  "generated_at": "2026-06-30 12:00:00",
  "scan_seconds": 30.1,
  "system": {
    "os": "macOS 15.5",
    "build": "...",
    "arch": "...",
    "user": "...",
    "home": "...",
    "filesystem": "APFS",
    "disk_name": "Macintosh HD",
    "disk_total": "1.0 TB",
    "disk_used": "500.0 GB",
    "disk_free": "500.0 GB",
    "purgeable": "",
    "disks": []
  },
  "top5": [
    {"rank": 1, "tier": "yellow", "size": "约 20.0 GB", "type": "应用数据", "name": "...", "path": "...", "note": "..."}
  ],
  "green": [
    {"name": "...", "path": "...", "size_estimate": "约 2.0 GB", "kill_processes": [], "trash_paths": ["..."], "commands": []}
  ],
  "yellow": [
    {"name": "...", "path": "...", "size": "约 8.0 GB", "content_profile": "...", "why_manual": "...", "disposal": "...", "risk": "...", "trash_paths": [], "open_note": ""}
  ],
  "red": [
    {"name": "...", "path": "...", "size": "约 5.0 GB", "why_keep": "...", "indirect_release": "...", "auto_reclaim": "", "app_paths": ["..."]}
  ],
  "denied": ["..."],
  "summary": {
    "overview": "...",
    "tier_stats": {"green": "约 2.0 GB", "yellow": "约 8.0 GB", "red": "约 5.0 GB"},
    "priority": ["..."],
    "long_term": ["..."]
  },
  "performance": {
    "overview": "发现部分进程 CPU 或内存占用偏高...",
    "cpu_top": [{"pid": 123, "name": "node", "cpu_percent": 80.0, "rss_mb": 500.0, "level": "green", "can_terminate": true}],
    "memory_top": [],
    "agent_processes": [],
    "terminable_pids": [123],
    "notes": []
  }
}
```

注意：`tier_stats` 用可解析的容量字符串开头，例如 `约 2.0 GB`。不要把系统文件、快照、虚拟内存计入红灯。
