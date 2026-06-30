# Windows 参考

## 重点目录

| 目录 | 内容 | 默认分级 |
| --- | --- | --- |
| `%LOCALAPPDATA%\Temp`、`%TEMP%` | 临时文件 | 绿灯 |
| `%LOCALAPPDATA%\pip\Cache`、`Yarn`、`uv`、`ms-playwright` | 开发/测试缓存 | 绿灯 |
| `%USERPROFILE%\.cache`、`.npm`、`.gradle`、`.m2`、`.nuget\packages` | 开发缓存 | 绿灯 |
| `%USERPROFILE%\Downloads` 安装包 | `.msi`、安装器 `.exe`、`.iso` | 绿灯 |
| `%LOCALAPPDATA%`、`%APPDATA%` | 应用数据、浏览器 Profile、聊天数据 | 黄灯 |
| `%USERPROFILE%\.codex`、`.claude`、`.cursor` | Agent 状态、会话和缓存混合 | 黄灯 |
| `C:\Program Files`、`Program Files (x86)` | 应用本体 | 红灯 |

## Windows 特殊点

- 多盘符时优先分析系统盘和用户目录；其他盘通常是用户资料或游戏库，默认黄灯。
- `C:\Windows\WinSxS`、`pagefile.sys`、`hiberfil.sys` 不要手删；建议用系统“存储感知”、磁盘清理或 DISM。
- 回收站移动使用 Windows Shell API；如果失败，提示用户改用“打开文件夹”手动处理。
