# CutBrio v0.8.1

**[推荐下载 CutBrio v0.8.1 · Windows x64 · 36.35 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.1/CutBrio-0.8.1-Windows-x64.zip)** · [SHA-256 校验清单](https://github.com/rongantang2/CutBrio/releases/download/v0.8.1/SHA256SUMS.txt)

完整解压 ZIP，双击 **CutBrio-0.8.1-Setup-x64.exe**。保留默认选项即可离线剪辑。编辑器免费使用，安装免密码。安装器和可选续传工具均未签名，请核对下载来源与校验值。

### 安装和接入 Codex

1. 如需更多编解码器和滤镜，勾选 **启用完整扩展**。首次从两个上游下载约 155 MB，可暂停续传，也可导入已保存的原包。安装后还可以运行 **媒体扩展管理.cmd** 下载或切换。
2. 双击 **运行自检.cmd** 试剪。已有 Codex CLI 的用户可双击 **接入Codex.cmd**。升级时建议安装到新目录，确认切换后重启 Codex，在新对话中调用 `cutbrio_doctor`。版本应为 0.8.1，启用扩展且未指定外部工具时，默认编码器下的 `media_mode` 应为 `full`。
3. 若常用包下载反复中断，可将 [Windows 续传工具](https://github.com/rongantang2/CutBrio/releases/download/v0.8.1/CutBrio-0.8.1-Resume-x64.exe) 保存到可写的空文件夹并运行。它会在同一目录分段下载并校验 ZIP，重新打开可续传，安装需手动进行。

### 这版改了什么

- 常用包从 128.9 MB 减到 36.35 MB。随附媒体工具不变，对应源码单独提供。
- 安装窗口分别显示两份扩展文件的进度、速度和重试状态。下载中断时保留已校验的分段，支持继续下载和离线导入。扩展自检成功后才启用。
- 导出 SRT 默认优先使用已标记字幕，避免混入章节标题。旧工程没有标记时优先取 T1。通过 `--srt-track T2` 指定轨道，或用 `--srt-track all` 导出全部文字。Codex 工具参数为 `srt_track`。

### 许可和其他下载

[随附 FFmpeg 9.1 对应源码、许可和构建脚本](https://github.com/rongantang2/CutBrio/releases/download/v0.8.1/FFmpeg-9.1-Source.zip) 免费提供。也可下载 [含上述第三方源码的套装 · 128.84 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.1/CutBrio-0.8.1-Windows-x64-WithMediaSource.zip)。两种套装的剪辑功能相同，完整扩展均需另行获取。第三方组件按各自许可使用。

v0.8.1 编辑器免费、闭源，详见包内 TERMS.txt。**[v0.7.1 是最后一个开源版本](https://github.com/rongantang2/CutBrio/releases/tag/v0.7.1)**，既有 GPL 权利保持不变。GitHub 自动生成的 v0.8.1 Source code 归档仅含发布说明与校验清单。

### English

[Download the recommended Windows x64 ZIP](https://github.com/rongantang2/CutBrio/releases/download/v0.8.1/CutBrio-0.8.1-Windows-x64.zip), extract it in full and run Setup. Offline editing works with the default tools. The optional 155 MB extension supports verified resume and local import. Run **运行自检.cmd** for a test edit and **接入Codex.cmd** to connect an installed Codex CLI. The installer and optional download helper are unsigned. SRT export now separates captions from titles and supports explicit track selection.

The editor is free to use and closed source. [Get the corresponding source and build scripts for the bundled FFmpeg tools](https://github.com/rongantang2/CutBrio/releases/download/v0.8.1/FFmpeg-9.1-Source.zip). [v0.7.1](https://github.com/rongantang2/CutBrio/releases/tag/v0.7.1) remains the final open-source editor release.
