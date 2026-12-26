# 半撇电脑体检

面向小白用户的 Mac / Windows 电脑体检 Skill。它会让 Agent 先做只读扫描，再生成一份本地网页报告，把磁盘可处理项分成绿灯、黄灯、红灯，并额外给出 CPU / 内存 / Agent 相关进程快照。

如果用户觉得电脑卡、Agent 运行慢，当前版本会排查磁盘压力、缓存膨胀、工具缓存、CPU 高占用和内存高占用进程。它还不是完整的系统维修工具，不会把网络、模型服务延迟、硬件故障或所有进程卡死包装成已诊断能力。

## 安装

在支持 Agent Skills 的客户端里，让 Agent 安装这个目录：

```text
https://github.com/banpie/banpie-skill-workstation-doctor/tree/main/banpie-workstation-doctor
```

你也可以直接对 Agent 说：

```text
帮我安装这个 skill：https://github.com/banpie/banpie-skill-workstation-doctor/tree/main/banpie-workstation-doctor
```

## 使用

安装后可以用这些说法触发：

```text
帮我看看电脑空间
C 盘满了，帮我清理一下
电脑最近有点卡，先帮我做个体检
帮我清一下缓存
```

默认流程会：

1. 说明扫描只读、不会自动删除。
2. 运行预检、快速磁盘扫描和进程快照。
3. 生成三色分级分析初稿和卡顿体检摘要。
4. 打开本地网页报告。
5. 用户在网页里确认后，文件只会移到废纸篓或回收站；进程只会对低风险白名单项二次确认后终止。

## 能排查哪些“卡”

当前版本能帮助判断这些情况：

- 磁盘空间紧张导致系统或应用变慢。
- 开发缓存、浏览器缓存、Playwright、Node、Python、Xcode、Docker 等工具缓存膨胀。
- Codex、Claude Code、Cursor、CodeBuddy、WorkBuddy 等 Agent 工具目录占用异常。
- CPU 或内存占用明显偏高的前台应用、浏览器、虚拟机、Agent 相关进程。
- 低风险开发/测试进程，例如 Vite、Playwright、pytest、Node dev server，可在报告中二次确认后终止。

当前版本不能完整诊断这些情况：

- Spotlight / 杀毒 / 同步盘 / 浏览器标签页导致的进程卡顿。
- 网络代理、DNS、模型服务或 API 延迟。
- 硬件故障、系统内核问题、复杂内存泄漏。

## 版本

当前测试版本：`v0.2.0`

## 许可

[MITNC-1.0（MIT + No Claude）](LICENSE)。第三方许可说明见 skill 内部的 `references/third-party-notice.md`。
