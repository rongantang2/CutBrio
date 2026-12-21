# CutBrio 0.8.4

**[下载 CutBrio 0.8.4 · Windows x64 + Linux x86_64 · 66.25 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/CutBrio-0.8.4-Unified-AI-Windows-Linux-x64.zip)** · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/SHA256SUMS.txt) · [FFmpeg 9.1 对应源码和构建脚本](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/FFmpeg-9.1-Source.zip)

这次更新让 AI 能对照工程检查成片，打包时带齐工程依赖，也能按需清理剪辑过程产生的临时文件。

## 更新内容

- **独立审片**　使用 `audit` 检查剪点、时间线空隙、字幕和声音。传入导出文件后，会对照工程重绘采样帧，遇到短时突变可追加检查。报告会列出疑点和检查范围。
- **导出画质保护**　正式 MP4 导出可开启 `quality_guard=true`，逐帧对照编码前后的缩略图。发现严重差异时停止交付。很小的局部变化、低反差细节及密集异常仍可能漏检。
- **工程交付**　O10 可以将选定版本及依赖去重写入 ZIP，校验后交付。完整解压，打开 `Project.cutbrio` 即可继续编辑。
- **临时文件管理**　P04 开启 `scratch=true`，再将本轮编号交给 O10，可在归档验证后自动清理。P09 可预查和单独收尾。原片、长期依赖和其他工程要用的文件请放在临时目录外。
- **AI 调用**　默认保留完整工程、候选列表和质量报告，去除 JSON 排版空白。只查询时长、数量可用 `inspect(section="summary")`。支持的工具可显式请求精简结果。标准多媒体模式可直接返回小型预览，无需额外保存文件。
- **Windows 图标**　安装、启动、接入和原有音效设置等程序换用双轨飞燕图标。

## 下载和使用

Windows x64 和 Linux x86_64 共用 `CutBrio-0.8.4-Unified-AI-Windows-Linux-x64.zip`。另附 `SHA256SUMS.txt` 和 Windows 媒体工具对应的 `FFmpeg-9.1-Source.zip`。请完整解压程序包到新目录，保留内层媒体 ZIP，先读根目录的 `START_HERE.md`。

在解压目录临时启动，Windows PowerShell 使用 `.\Windows\CutBrio.exe start`，Linux 使用 `sh ./Linux/cutbrio.sh start`。如需固定安装并接入支持的客户端，将 `start` 换为 `configure --client auto`。保留原有配置，确认要替换同名服务后再使用 `--replace`。刷新客户端后通过 `doctor` 核对版本 0.8.4，构建标识为 `084-release`。

Windows 基础功能可离线使用，程序未签名。Linux 首次准备需 Python 3.8 以上版本和约 73 MB 的 Alpine 依赖，也可使用已校验的缓存。Linux 单人美颜另需 glibc 2.28 以上版本、libstdc++、EGL 与 GLESv2。详见随包第三方说明。

CutBrio 0.8.4 编辑器免费使用、闭源。许可与第三方声明见包内 TERMS.txt、Windows/THIRD_PARTY.md 和 Linux/THIRD_PARTY.md。GitHub 自动生成的 Source code 归档仅含发布说明和校验值。此前开源版本的许可不变。

## English

[Download CutBrio for Windows x64 and Linux x86_64](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/CutBrio-0.8.4-Unified-AI-Windows-Linux-x64.zip). This release adds timeline and export checks, optional frame-by-frame thumbnail comparison for MP4 exports, verified project ZIPs and managed temporary files. MCP retains complete results by default. Small or low-contrast defects may escape detection.

Extract the entire ZIP and read START_HERE.md. Use start for a temporary session or configure --client auto to install and connect a supported client. The unsigned Windows build works offline. Linux needs Python 3.8+ and about 73 MB of Alpine packages on first use, or a prepared cache. The editor is free to use and closed source.
