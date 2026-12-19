# CutBrio v0.8.0

**[推荐下载 CutBrio v0.8.0 · Windows x64 · 128.9 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.0/CutBrio-0.8.0-Windows-x64-Full-Setup.zip)** · [SHA-256 校验](https://github.com/rongantang2/CutBrio/releases/download/v0.8.0/SHA256SUMS.txt)

通过自己的 Skill 指定剪辑节奏、字幕风格和配图规则，让 Codex 调用 CutBrio 在本地完成多轨剪辑、预览和导出。

### 安装与接入

1. 完整解压 ZIP，运行 **CutBrio-0.8.0-Setup-x64.exe**。安装免密码，程序尚未数字签名。升级请先备份工程，选择新目录安装。
2. 默认保留随附的 FFmpeg 和 FFprobe 即可离线剪辑。需要更多编解码器、硬件接口或滤镜时，勾选 **启用完整扩展**。首次会从 Gyan 和 FFmpeg-Builds 直接下载约 155 MB，并校验文件。已有原包也可离线导入，详见包内《媒体扩展说明》。
3. 安装后双击 **运行自检.cmd** 试剪。已有 Codex CLI 时，运行 **接入Codex.cmd**，确认是否切换旧配置。重启 Codex，在新对话中调用 `cutbrio_doctor` 确认版本。使用 Codex 或其他模型服务可能需要联网。

### 本版变化

- 媒体工具可独立运行、替换。使用 **媒体扩展管理.cmd** 可在完整扩展与随附工具间切换。
- 扩展补齐旧完整版的 201 个媒体注册项，包括 81 个编解码项和 87 个滤镜。硬件加速及部分插件仍依赖相应的设备、驱动和运行环境。
- 保留 306 项编号操作、200 个特效、300 套花字模板和 92 种音效。支持 H.264、HEVC 导出与 HDR 转 SDR。

### 许可与旧版本

v0.8.0 编辑器免费使用、闭源，许可范围见包内 TERMS.txt。该文件保留验收构建的“本地候选版”字样，本次正式发布沿用同一份已校验的安装包。第三方软件依各自许可提供。随附 FFmpeg 工具的对应源码和构建脚本已包含在 ZIP 内的 FFmpeg-9.1-Source.zip。

**[v0.7.1 是最后一个开源版本](https://github.com/rongantang2/CutBrio/releases/tag/v0.7.1)**，已授予的 GPL 权利保持不变。GitHub 为 v0.8.0 自动生成的 Source code 归档仅含发布说明与校验文件。安装请使用页面顶部的推荐下载。

### English

Download the Windows x64 ZIP above, extract all files and run the setup executable. The unsigned installer works offline with the bundled media tools. Opt in to the additional 155 MB download for the full media extension, or import your saved upstream archives. Run `运行自检.cmd` to test and `接入Codex.cmd` to connect Codex. The v0.8.0 editor is free to use and closed source. v0.7.1 is the final open-source version. The ZIP includes corresponding source for the bundled FFmpeg tools under their own licenses.
