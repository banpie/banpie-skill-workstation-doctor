---
name: banpie-workstation-doctor
description: >
  半撇电脑体检：面向小白用户的 macOS / Windows 工作电脑磁盘空间体检与安全清理助手。
  Use when users say their Mac/Windows computer, C drive, disk, storage, cache, downloads,
  workspace, or Agent work environment is full, short on space, slow because of possible storage
  pressure, or needs cleanup/体检/清垃圾/清缓存/磁盘清理/电脑空间不够/C盘满了/电脑卡/Agent 很慢。
  Version 2 scans storage/cache plus a CPU and memory process snapshot, then generates a
  beginner-friendly local HTML report with cleanup guidance and guarded process actions. It can
  identify obvious high CPU/RAM processes and terminate only low-risk allowlisted dev/test processes
  after user confirmation. It does not diagnose network, model latency, hardware faults, or every
  possible process hang.
---

# 半撇电脑体检

对 macOS / Windows 做一轮电脑体检，生成一份小白能看懂的本地网页报告。当前版本覆盖两类问题：磁盘空间/缓存膨胀，以及 CPU/内存高占用进程快照；网络、模型服务延迟、硬件故障仍属于后续模块。

## 工作流

1. 先读 [references/onboarding.md](references/onboarding.md)，用其中的短说明告诉用户：扫描只读、耗时可能较久、不会自动删除、网页按钮只移废纸篓/回收站。
2. 定位当前 skill 目录，不要写死历史路径。用跨平台入口运行预检、磁盘扫描、进程体检和分析初稿：

```bash
python3 scripts/doctor.py prepare
```

3. `doctor.py prepare` 会在系统临时目录生成 `banpie-workstation-scan.json` 和 `banpie-workstation-analysis.json`，终端会打印具体路径。
4. 如果快速体检明显遗漏主要占用，或用户明确要深度扫描，再运行 `python3 scripts/doctor.py prepare --deep`。
5. 根据 `system.os` 读取平台参考：macOS 读 [references/macos.md](references/macos.md)，Windows 读 [references/windows.md](references/windows.md)。同时读 [references/cleanup-policy.md](references/cleanup-policy.md) 和 [references/analysis-schema.md](references/analysis-schema.md)。
6. 打开分析 JSON，只在证据充分时修正分类、说明和优先级；不要夸大可释放空间，不要把正常系统文件列成可清理项。
7. 默认启动本地报告服务：

```bash
python3 scripts/doctor.py serve
```

只在用户明确要留存/分享静态文件时使用：

```bash
python3 scripts/doctor.py static
```

## 安全边界

- 扫描阶段只允许读元信息、统计大小、列目录；不要移动、删除、改权限或清空废纸篓/回收站。
- 对话里不要代替用户删除文件。清理只能由用户在本地网页二次确认后触发。
- 网页服务提供 `trash`、`open`、`open_monitor`、`terminate_process`：绿灯文件可移废纸篓/回收站；黄灯文件只能打开目录或移动核实过的安全子路径；红灯文件只能打开/定位；低风险开发/测试进程可二次确认后终止。
- 不要终止系统进程、Finder/WindowServer/loginwindow、当前报告服务、Agent 主进程、编辑器、同步盘、数据库或无法确认安全的进程。
- 不提供不可恢复删除，不生成 `rm -rf`、`Remove-Item -Recurse -Force` 等危险命令作为推荐动作。
- 发现权限不足或统计超时目录时，报告要说明“可能遗漏体量”，不要假装全盘已完全扫描。

## 分析口径

- 绿灯：纯缓存、临时文件、安装包残留、可再生开发缓存和常见 Agent 工具缓存。
- 黄灯：下载资料、离线内容、聊天/浏览器/应用数据、项目目录、容器数据，需要用户判断。
- 红灯：应用本体、系统组件、运行中工具核心数据，只给正规卸载或系统设置路径。
- “电脑卡 / Agent 很慢”场景：同时看磁盘压力、工具缓存、CPU Top、内存 Top 和 Agent 相关进程；不要声称已经诊断网络、模型服务、硬件故障或所有进程卡死。

## 对话收尾

报告打开后，在对话里只给三句话摘要：

1. 估算最值得处理的总空间和最大占用来源。
2. 建议先处理的 2-3 项。
3. 风险最高或最不建议手动动的一项。
