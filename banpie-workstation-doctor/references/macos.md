# macOS 参考

## 重点目录

| 目录 | 内容 | 默认分级 |
| --- | --- | --- |
| `~/Library/Caches/*` | 应用缓存、浏览器缓存、工具缓存 | 绿灯 |
| `~/.cache/*`、`~/.npm`、`~/.pnpm-store`、`~/.gradle`、`~/.m2` | 开发缓存 | 绿灯 |
| `~/Library/Developer/Xcode/DerivedData` | Xcode 构建产物 | 绿灯 |
| `~/Library/Developer/CoreSimulator` | 模拟器数据，可能含用户测试数据 | 黄灯 |
| `~/Library/Containers/*` | 沙盒应用数据、离线内容、聊天数据 | 黄灯 |
| `~/Library/Application Support/*` | 应用数据、浏览器 Profile、Agent 状态 | 黄灯 |
| `~/Downloads` 安装包 | `.dmg`、`.pkg`、`.iso` 等 | 绿灯 |
| `/Applications/*.app` | 应用本体 | 红灯 |

## macOS 特殊点

- APFS 可清除空间、Time Machine 本地快照、swap 通常不要列成红灯卡片；写进长期建议。
- Finder 自动化授权只在用户点击移废纸篓时出现，扫描阶段不需要。
- 对 `.app` 使用 `open -R` 定位，不要直接 `open` 启动应用。
