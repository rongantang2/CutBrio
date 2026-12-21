# CutBrio

**把你的剪辑习惯写进 Skill，让 AI 剪出你的风格。**

从哪里切镜头、字幕怎么排，到什么时候插入配图，你都可以在自己的 Skill 里设定。Codex 根据这些规则调用 CutBrio，在 Windows 或 Linux 本地完成剪辑，保留可继续修改的多轨工程。

**[推荐下载 CutBrio v0.8.4 · Windows x64 + Linux x86_64 · 66.25 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/CutBrio-0.8.4-Unified-AI-Windows-Linux-x64.zip)** · [安装说明](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.4) · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/SHA256SUMS.txt) · [English](README.md)

完整解压后先读 **START_HERE.md**，保留内部媒体 ZIP。Windows 支持离线剪辑、小窗和可选完整媒体扩展。Linux 首次准备需要 Python 3.8+，从 Alpine 官方源下载并校验约 73 MB 依赖，可提前准备离线缓存，详见 Linux/THIRD_PARTY.md。 [FFmpeg 9.1 source / 对应源码](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/FFmpeg-9.1-Source.zip)

**0.8.4 更新** · 用 `audit` 对照工程检查成片，导出 MP4 时可开启 `quality_guard` 逐帧比对缩略图。用 `O10` 将工程和素材打包并校验，按需清理本轮临时文件。MCP 默认保留完整结果。

支持单人磨皮和瘦脸。首次启用时磨皮 42、瘦脸 21，均可单独调节至 0–100。处理在本机完成。先检查 doctor 的 beauty.available，Linux 美颜还需要 glibc 2.28+、libstdc++、EGL 和 GLESv2。

v0.8.4 编辑器免费使用、闭源，许可与第三方声明见安装包。**[v0.7.1 是最后一个开源版本](https://github.com/rongantang2/CutBrio/releases/tag/v0.7.1)**。本仓库保留此前公开的代码和文档。GitHub 为 v0.8.4 自动生成的 Source code 归档仅含说明和校验文件。

[![一句话让 AI 剪片，三张图加一段音乐](docs/media/cutbrio-demo.png)](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)

**[下载 39 秒宣传片](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)** · 1080p · MP4

前半段是 Codex 剪出《逐光》的 0.5.0 实录，画面中的产品名已更新。后半段展示 CutBrio 0.7.0 的花字和音效试听。

> 把第 50 帧之后的画中画改成椭圆，逐渐放大。给我看剪点前后六帧，等我确认再导出。

Codex 等 MCP 客户端负责理解要求和选择剪法。CutBrio 在本机执行操作、保存版本、返回画面和音频，最后导出视频。也可直接用命令行。无需 CutBrio 账号或独立剪辑窗口。

### 试剪与接入

在完整解压后的目录运行下方对应命令。start 临时使用。固定安装并接入 Codex 时将 start 换成 `configure --client codex`。确认需要切换已有服务时再加 `--replace`。重启客户端，在新会话用 cutbrio_doctor 确认生效。

**Windows PowerShell**

~~~powershell
.\Windows\CutBrio.exe start
~~~

**Linux**

~~~sh
sh ./Linux/cutbrio.sh start
~~~

> 请先调用 cutbrio_doctor，确认 CutBrio 已就绪。用 cutbrio_demo 在当前目录新建“试剪”工程，检查时间线。从第 50 帧开始，把画中画改成椭圆，在 36 帧内将缩放从 0.32 平滑增至 0.53，保持背景和声音不变。请给我看第 42、46、49、50、51、75 帧修改前后的对比图，保留旧版，等我确认再导出修改版。

分享工程时用 O10 打包，保持工程、素材和清单在一起。ZIP 解压改变时间戳时，CutBrio 会核对打包素材的 SHA-256。

[命令行对照步骤](GUIDE.zh-CN.md) · [更多客户端配置](examples/mcp.json) · [批量操作 JSON](examples/edits.json)

| 想做什么 | 从这里开始 |
| --- | --- |
| 精剪与纠错 | [306 项操作](docs/编号调用.md)，支持试运行、版本核对、撤销和恢复 |
| 画面和动画 | [200 个特效](docs/特效.md)，支持关键帧、转场、画中画和蒙版 |
| 字幕与音效 | [300 套花字、80 个合成音效](docs/花字与音效.md)，双平台包另附 12 个 MP3，支持 SRT 和外部录音 |
| 验收与交付 | [色彩处理](docs/色彩管理.md)、PNG 拼图、WAV、H.264/AAC MP4、解码校验、成片审片和工程归档 |

### 使用前请了解

- 当前面向 Windows x64 和 Linux x86_64，成片为 SDR BT.709。语音转写、模型服务与素材授权由调用方处理。
- 本机渲染与模型服务的数据使用范围不同。MCP 客户端能收到文件路径、画面和音频，连接云模型前请检查其数据设置。只连接可信客户端，只打开可信工程和媒体。
- Windows 安装包未签名，不含用户音效目录或个人配置。安装完成后剪辑可离线执行。

[v0.7.1 开发与构建](docs/开发.md) · [参与贡献](CONTRIBUTING.md) · [安全反馈](SECURITY.md) · [更新记录](CHANGELOG.md)

[v0.7.1 开源版](https://github.com/rongantang2/CutBrio/tree/v0.7.1)的原创代码采用 [GPL-3.0-only](LICENSE)，可商用。再分发须遵守许可证。详见[开源版第三方组件](THIRD_PARTY.md)。
