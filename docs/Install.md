# Windows x64 · 安装与排错

[English instructions below](#english)

请从 [Releases](https://github.com/rongantang2/CutBrio/releases/latest) 获取 `CutBrio-0.7.0-windows-x64-setup.zip` 和 `SHA256SUMS.txt`。在下载目录执行以下命令，核对输出与清单中同名文件一致。

```powershell
Get-FileHash .\CutBrio-0.7.0-windows-x64-setup.zip -Algorithm SHA256
```

1. 完整解压到可写的本机短路径，例如 `D:\Tools`，不要在 ZIP 中直接运行。需要 Windows x64、.NET Framework 4.x、系统 tar.exe 和联网安装时的 curl.exe。安装包未签名。
2. 关闭本目录正在运行的 CutBrio 和 MCP 服务。双击 `Setup.cmd`，等待 `CutBrio is ready`。它下载并核验下表的归档，只提取七个 DLL 到当前目录的 `runtime\engine`。无需管理员权限、独立 Python 或 FFmpeg 命令行工具。
3. 双击 `运行自检.cmd` 或打开 PowerShell 执行 `.\CutBrio.exe demo ".\Trial"`。目录必须是新的。工程可用 `.\CutBrio.exe inspect ".\Trial\Demo.cutbrio" --section clips` 查看。
4. [连接 Codex](../README.zh-CN.md)。升级请解压到新目录，在副本中打开旧工程，修改配置路径后重启客户端。

## 手动下载与离线安装 / Offline archives

| Save as | Upstream archive | SHA-256 |
| --- | --- | --- |
| gyan.7z | [Gyan 9.1 x64 shared](https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-full_build-shared.7z) | `6bc6f09cd4379ed914489728044c1e0115861a9d47f7a1c07d71b8bec02708d7` |
| bt.zip | [FFmpeg-Builds 9.1 x64 GPL shared](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-12-17-12-44/ffmpeg-n9.1-54-gc04ebf51dc-win64-gpl-shared-9.1.zip) | `23ef0844f2fcf952eac50a7cdf34e374be8afd83a080d42c2c2006dabe30f385` |

在可联网设备上获取并按第一列命名，保持压缩状态，放在同一个文件夹。以下路径替换成自己的归档目录。此模式不访问网络。也兼容[开发文档](开发.md)列出的已固定哈希的早期归档。

```powershell
.\Setup.cmd --offline --cache "D:\CutBrioCache"
```

- 校验失败时检查下载是否完整，移走损坏的文件再试。不要禁用校验。自动下载缓存在 `build\native050`。
- DLL 占用时先关闭旧服务。出现文字缺失时请检查系统中文字体。EXE 无参数时显示命令帮助。
- 不要将自用音效、工程、带路径的日志和安装后的运行目录提交到仓库。卸载前自行备份工程和素材。

## English

Download the setup ZIP and SHA256SUMS.txt from Releases. Use the PowerShell command above to verify the ZIP. Extract the entire folder to a writable local path. Use Windows x64 with .NET Framework 4.x and the system tar.exe and curl.exe. This build is unsigned.

Close CutBrio and its MCP sessions. Run **Setup.cmd** and wait for **CutBrio is ready**. Setup fetches the two archives above, checks the SHA-256 digests and extracts seven libraries into `runtime\engine`. For offline setup, save both archives under the exact names shown above in one folder and run the `--offline --cache` command. Replace the example path with your folder. No system Python installation is needed.

Run `.\CutBrio.exe doctor` and the [example](../README.md). If an archive fails verification, move the damaged download out of the cache and retry. Keep the entire folder together. Install updates into a fresh folder and back up projects before opening them in a newer version.
