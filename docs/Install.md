# Windows x64 · 安装与排错

[English instructions below](#english)

## 离线版（推荐）

**[推荐下载 Windows x64 离线版 · 42.2 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-windows-x64-offline.zip)** · [对应源码](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-offline-source.zip) · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/SHA256SUMS-offline.txt)

已内置 FFmpeg 9.1，解压即可本地剪辑。HDR 转 SDR 使用 CPU。需要 libplacebo GPU 色彩转换或其他扩展编解码器时，可选[联网安装版](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-windows-x64-setup.zip)。Codex 登录和模型服务可能需要网络。

1. 在 PowerShell 运行 `Get-FileHash .\CutBrio-0.7.1-windows-x64-offline.zip -Algorithm SHA256`，核对离线版清单里的同名文件。
2. 完整解压到可写目录，双击 **运行自检.cmd**，检查新建的 Demo.mp4 和 frame.png。
3. 已安装 Codex CLI 时双击 **接入Codex.cmd**，重启 Codex，在新对话要求调用 cutbrio_doctor。也可以[手工配置](../README.zh-CN.md)。无需运行 Setup.cmd。
4. Windows x64 程序未签名。升级时使用新目录，不要将不同构建的 DLL 混在一起。见[分发说明](../THIRD_PARTY.md)。

## 联网安装版

以下步骤仅适用于以 `-setup.zip` 结尾的附件。

请从 [Releases](https://github.com/rongantang2/CutBrio/releases/latest) 获取 `CutBrio-0.7.1-windows-x64-setup.zip` 和 `SHA256SUMS.txt`。在下载目录执行以下命令，核对输出与清单中同名文件一致。

```powershell
Get-FileHash .\CutBrio-0.7.1-windows-x64-setup.zip -Algorithm SHA256
```

1. 完整解压到可写的本机短路径，例如 `D:\Tools`，不要在 ZIP 中直接运行。需要 Windows x64、.NET Framework 4.x、系统 tar.exe 和联网安装时的 curl.exe。安装包未签名。
2. 关闭本目录正在运行的 CutBrio 和 MCP 服务。双击 `Setup.cmd`，等待 `CutBrio is ready`。它下载并核验下表的归档，只提取七个 DLL 到当前目录的 `runtime\engine`。无需管理员权限、独立 Python 或 FFmpeg 命令行工具。
3. 双击 `运行自检.cmd` 或打开 PowerShell 执行 `.\CutBrio.exe demo ".\Trial"`。目录必须是新的。工程可用 `.\CutBrio.exe inspect ".\Trial\Demo.cutbrio" --section clips` 查看。
4. 双击 **接入Codex.cmd**，重启 Codex，新开对话调用 `cutbrio_doctor`。确认返回 0.7.1。若已有不同的同名服务，输入 YES 才会替换该项。有自定义参数、权限或超时设置时，建议取消并[手动更新路径](../README.zh-CN.md)。升级请解压到新目录，在副本中打开旧工程。

### 用联网安装版生成自用离线副本

在联网电脑的原始解压目录双击 **生成离线包.cmd**。两个归档共约 155 MB，和 Setup 共用缓存。完成后程序目录旁会出现以 `-offline.zip` 结尾的压缩包。它仅包含已核对的发行文件和从已验证归档提取的七个库，不加入本机工程、设置或新增音效。请保留原始程序目录名，重做前移走旧的离线包。将 ZIP 带到自己的离线电脑，完整解压，直接运行自检和接入步骤。该包供本机和自有设备使用，分享项目请使用 O10。[第三方说明](../THIRD_PARTY.md)

### 网络慢或中断

安装包约 24 MB，首次安装总下载量约 179 MB。两个归档并行分块下载，分别显示进度。再次运行会复用已完成的块，校验通过后才解压。若网络不支持分段，将尝试单连接下载。离线安装时，也可以手动提供下面两份归档。

## 手动下载与离线安装 / Offline archives

| Save as | Upstream archive | SHA-256 |
| --- | --- | --- |
| gyan.7z | [Gyan 9.1 x64 shared](https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-full_build-shared.7z) | `6bc6f09cd4379ed914489728044c1e0115861a9d47f7a1c07d71b8bec02708d7` |
| bt.zip | [FFmpeg-Builds 9.1 x64 GPL shared](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-12-17-12-44/ffmpeg-n9.1-54-gc04ebf51dc-win64-gpl-shared-9.1.zip) | `23ef0844f2fcf952eac50a7cdf34e374be8afd83a080d42c2c2006dabe30f385` |

在可联网设备上获取并按第一列命名，保持压缩状态，放在同一个文件夹。以下路径替换成自己的归档目录。此模式不访问网络。也兼容[开发文档](开发.md)列出的已固定哈希的早期归档。

```powershell
.\Setup.cmd --offline --cache "D:\CutBrioCache"
```

- 联网安装发现缓存损坏时会将其改名为 `原文件名.invalid-随机编号` 并重新下载。离线模式下需要手动更换损坏的归档。不要禁用校验。自动下载缓存在 `build\native050`。
- DLL 占用时先关闭旧服务。出现文字缺失时请检查系统中文字体。EXE 无参数时显示命令帮助。
- 不要将自用音效、工程、带路径的日志和安装后的运行目录提交到仓库。卸载前自行备份工程和素材。

## English

**[Recommended · Windows x64 offline ZIP · 42.2 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-windows-x64-offline.zip)** · [Matching source](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-offline-source.zip) · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/SHA256SUMS-offline.txt)

Includes FFmpeg 9.1 for local editing. HDR conversion uses the CPU. For libplacebo GPU color processing or additional codecs, choose the [online installer](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-windows-x64-setup.zip). Codex login and model services may require a connection. Verify against SHA256SUMS-offline.txt, extract into a new writable directory, run **运行自检.cmd**, then **接入Codex.cmd**. Restart Codex and check cutbrio_doctor. Both builds are unsigned.

### Online installer only

Download the setup ZIP and SHA256SUMS.txt from Releases. Use the PowerShell command above to verify the ZIP. Extract the entire folder to a writable local path. Use Windows x64 with .NET Framework 4.x and the system tar.exe and curl.exe. This build is unsigned.

Close CutBrio and its MCP sessions. Run **Setup.cmd** and wait for **CutBrio is ready**. Setup fetches the two archives above, checks the SHA-256 digests and extracts seven libraries into `runtime\engine`. For offline setup, save both archives under the exact names shown above in one folder and run the `--offline --cache` command. Replace the example path with your folder. No system Python installation is needed.

For a ready-to-use offline ZIP on your own machines, run **生成离线包.cmd** in a fresh, unmodified setup directory on a connected computer. Copy the resulting sibling ZIP to the other PC, extract it and run **运行自检.cmd**. No further downloads are needed for editing.

Run **接入Codex.cmd** with Codex CLI available. Restart Codex and ask it to call `cutbrio_doctor`. See the [example and manual configuration](../README.md). If an archive fails verification, move the damaged download out of the cache and retry. Keep the entire folder together. Install updates into a fresh folder and back up projects before opening them in a newer version.
