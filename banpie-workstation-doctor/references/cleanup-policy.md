# 清理分级规则

## 绿灯

可移到废纸篓/回收站，通常可再生：

- 系统和应用缓存：`Caches`、`Cache`、`Temp`、`tmp`。
- 开发缓存：`pip`、`uv`、`npm`、`pnpm-store`、`yarn`、`gradle`、`m2`、`nuget`、`cargo`、`go-build`。
- Xcode 构建产物：`DerivedData`、旧模拟器缓存。
- Playwright / 浏览器测试缓存：`ms-playwright`、`playwright` cache。
- 下载目录里的安装包残留：`.dmg`、`.pkg`、`.mpkg`、`.msi`、安装器 `.exe`、`.iso`。

绿灯仍然只移废纸篓/回收站，不推荐不可恢复删除。可能正在使用的工具缓存，要提示关闭对应 App 或终端任务。

## 黄灯

需要用户判断，不要默认清理：

- 下载目录里的文档、压缩包、视频、设计稿。
- App 数据：浏览器 Profile、聊天记录、离线视频、同步盘、知识库、数据库。
- Agent 状态和会话目录：`.codex`、`.claude`、`.cursor`、`CodeBuddy`、`WorkBuddy`。
- Docker、虚拟机、项目代码、`node_modules` 所在项目目录。

黄灯默认给“打开文件夹”。只有能确认是安全子路径时才给 `trash_paths`，并且只能移废纸篓/回收站。

## 红灯

只解释和定位，不给清理按钮：

- `/Applications/*.app`、`Program Files` 里的应用本体。
- 系统组件、驱动、更新组件、虚拟内存、休眠文件。
- 运行中工具的核心数据目录。

红灯建议写“正规卸载/系统设置/应用内清理”路径，避免让小白手动拖删系统目录。

## Agent 工作站常见缓存

- Codex / Claude Code / Cursor / CodeBuddy / WorkBuddy 的缓存可以清，但会话、配置、登录态通常不可自动清。
- Node、Python、Playwright、Docker、Xcode 缓存常导致 Agent 项目越跑越大，优先列入绿灯或黄灯建议。
- 如果用户说 Agent 卡顿，只把“磁盘压力和缓存膨胀”作为本轮结论，不诊断 RAM/CPU。
