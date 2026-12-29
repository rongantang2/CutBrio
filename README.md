# CutBrio 0.8.6

**[下载 CutBrio 0.8.6 · Windows x64 · 285.31 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/CutBrio-0.8.6-Setup-AI.zip)** · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/SHA256SUMS.txt) · [FFmpeg 9.1 对应源码](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/FFmpeg-9.1-Source.zip)

## 这次更新了什么

- **30 款中文字体，来自 17 个家族。** 字幕和花字可选思源黑体、思源宋体、得意黑、霞鹜文楷等。按需加载，无需安装到系统。未指定新字体的工程沿用原字体设置。[查看同字号样张](https://github.com/rongantang2/CutBrio/blob/b73278fc29b8e5c1faf270695e67e3291bfa67d7/docs/media/cutbrio-fonts-086.png)
- **花字排版更清楚。** 优化小字号边缘、中文标点换行和装饰细节。保留 300 套模板的编号，旧工程重新渲染时请核对换行和装饰。
- **口播剪辑与审片。** 可在本机保存人物美颜和调色设置，支持人像抠图。在支持的硬件上可加速解码和画面缩放。用 `smart_precheck` 集中查看工程预览和音频，用 `full_review=true` 在正式导出时检查成片。

> 试试这样告诉 AI：“正文字幕用思源黑体 Medium，提问卡用得意黑。先给我看两张原尺寸预览，确认没有缺字或换行问题后再导出。”

### 安装与使用

1. 完整解压到新目录，保留内部媒体 ZIP。先读包内 `README.md`。Windows 程序未签名。
2. 在解压目录用 PowerShell 运行 `.\CutBrio.exe start` 临时试用。固定接入 Codex 可用 `.\CutBrio.exe configure --client codex`，确认替换已有连接时加 `--replace`。
3. 刷新客户端工具或重启后，在新会话中调用 `cutbrio_doctor`，确认构建号为 `086-font01`。用 `P10` 查询 `{"kind":"bundled_fonts"}`，把所选字款的 `file` 填入 `style.font`。按需加载只负责载入选中的字体，具体选字由用户或剪辑规则决定。

本版仅提供 Windows x64。Linux 用户可继续使用 [0.8.4 双平台版](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.4)。编辑器免费使用、闭源，许可与第三方声明见包内文件。GitHub 自动生成的 Source code 归档仅含发布说明和校验值。

## English

**[Download CutBrio 0.8.6 for Windows x64](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/CutBrio-0.8.6-Setup-AI.zip)** · [Checksums](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/SHA256SUMS.txt)

- **30 Chinese font faces from 17 families.** Choose Source Han Sans, Source Han Serif, Smiley Sans, LXGW WenKai and more for captions and animated titles. CutBrio loads fonts on demand without installing them in Windows. Existing projects keep their font settings. [Compare all 30 faces](https://github.com/rongantang2/CutBrio/blob/b73278fc29b8e5c1faf270695e67e3291bfa67d7/docs/media/cutbrio-fonts-086.png)
- **Clearer animated titles.** Improved small type, line breaks around Chinese punctuation and decorative details. All 300 template IDs remain available. Check wrapping and decoration when rendering older projects.
- **Portrait editing and review.** Save local beauty and color profiles, cut out a speaker and use hardware decoding and scaling on supported systems. Use `smart_precheck` for project previews and audio, then `full_review=true` to check the exported MP4.

Extract the entire ZIP, keep the inner media archive intact and read `README.md`. Run `.\CutBrio.exe start` in PowerShell for a temporary session or `.\CutBrio.exe configure --client codex` to connect Codex. Add `--replace` only to replace an existing connection. After restarting the client, check for build `086-font01` with `cutbrio_doctor`.

The Windows build is unsigned. The editor is free to use and closed source. GitHub’s automatic source archives contain release notes and checksums only. [Linux downloads for 0.8.4](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.4)
