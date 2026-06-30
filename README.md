# 半撇电脑体检

面向小白用户的 Mac / Windows 电脑体检 Skill。当前版本先聚焦磁盘空间：它会让 Agent 先做只读扫描，再生成一份本地网页报告，把可处理项分成绿灯、黄灯、红灯，帮助用户安全地清理缓存、下载残留和常见工作工具缓存。

如果用户觉得电脑卡、Agent 运行慢，当前版本会先排查磁盘压力、缓存膨胀和工具缓存。它还不是完整的性能诊断工具，不会把 CPU、运行内存、进程卡死、网络或模型延迟包装成已诊断能力。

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
2. 运行预检和快速磁盘扫描。
3. 生成三色分级分析初稿。
4. 打开本地网页报告。
5. 用户在网页里确认后，只会移到废纸篓或回收站。

## 能排查哪些“卡”

当前版本能帮助判断这些情况：

- 磁盘空间紧张导致系统或应用变慢。
- 开发缓存、浏览器缓存、Playwright、Node、Python、Xcode、Docker 等工具缓存膨胀。
- Codex、Claude Code、Cursor、CodeBuddy、WorkBuddy 等 Agent 工具目录占用异常。

当前版本不能完整诊断这些情况：

- CPU 被某个进程打满。
- 运行内存不足或内存泄漏。
- Spotlight / 杀毒 / 同步盘 / 浏览器标签页导致的进程卡顿。
- 网络代理、DNS、模型服务或 API 延迟。

## 版本

当前测试版本：`v0.1.1`

## 许可

MIT。第三方许可说明见 skill 内部的 `references/third-party-notice.md`。
