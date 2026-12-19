# CutBrio

**把你的剪辑习惯写进 Skill，让 AI 剪出你的风格。**

从哪里切镜头、字幕怎么排，到什么时候插入配图，你都可以在自己的 Skill 里设定。Codex 根据这些规则调用 CutBrio，在 Windows 本地完成剪辑，保留可继续修改的多轨工程。

**[推荐下载 CutBrio v0.8.2 · Windows x64 · 36.36 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.2/CutBrio-0.8.2-Windows-x64.zip)** · [安装说明](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.2) · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.8.2/SHA256SUMS.txt) · [English](README.md)

完整解压后，运行 **CutBrio-0.8.2-Setup-x64.exe**。随附工具支持离线剪辑。需要更多编解码器和滤镜时，可勾选“启用完整扩展”，首次从上游下载约 155 MB，也可以导入已保存的原包。安装程序和可选续传工具均未签名。 [常用包下载续传工具](https://github.com/rongantang2/CutBrio/releases/download/v0.8.2/CutBrio-0.8.2-Resume-x64.exe) · [随附 FFmpeg 对应源码与构建脚本](https://github.com/rongantang2/CutBrio/releases/download/v0.8.2/FFmpeg-9.1-Source.zip)

下载器和完整扩展都会自动重试、校验分段。下载常用包时，请保留下载器旁的 .part 文件，再次运行即可续传。扩展下载中断时，请保留安装目录中的 Upstream 文件夹，运行 **媒体扩展管理.cmd** 并选 1 继续。

v0.8.2 编辑器免费使用、闭源，许可与第三方声明见安装包。**[v0.7.1 是最后一个开源版本](https://github.com/rongantang2/CutBrio/releases/tag/v0.7.1)**。本仓库保留此前公开的代码和文档。GitHub 为 v0.8.2 自动生成的 Source code 归档仅含说明和校验文件。

[![一句话让 AI 剪片，三张图加一段音乐](docs/media/cutbrio-demo.png)](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)

**[下载 39 秒宣传片](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)** · 1080p · MP4

前半段是 Codex 剪出《逐光》的 0.5.0 实录，画面中的产品名已更新。后半段展示 CutBrio 0.7.0 的花字和音效试听。

> 把第 50 帧之后的画中画改成椭圆，逐渐放大。给我看剪点前后六帧，等我确认再导出。

Codex 等 MCP 客户端负责理解要求和选择剪法。CutBrio 在本机执行操作、保存版本、返回画面和音频，最后导出视频。也可直接用命令行。无需 CutBrio 账号、模型权重或独立剪辑窗口。

### 第一次试剪

1. 下载上方推荐的 ZIP，校验并完整解压，运行安装程序。安装后打开安装目录。无需另装 FFmpeg、Python 或 Skill。
2. 双击 **运行自检.cmd**，打开新建目录中的 Demo.mp4 和 frame.png，检查画面和声音。
3. 双击 **接入Codex.cmd**，按下方说明接入。仅使用命令行的用户可跳过此步。

### 把 CutBrio 接到 Codex

直接通过 MCP 或命令行使用 CutBrio，无需另装 Skill。你也可以让 Codex 按自己的 Skill 执行剪辑。[旧工程迁移说明](docs/Migration.md)

接入脚本会检查安装并调用 Codex CLI 完成注册。遇到已有的不同配置会先询问。重启 Codex，新建对话，在新的空工作目录里试用下面的提示词。

> 请先调用 cutbrio_doctor，确认 CutBrio 已就绪。用 cutbrio_demo 在当前目录新建“试剪”工程，检查时间线。从第 50 帧开始，把画中画改成椭圆，在 36 帧内将缩放从 0.32 平滑增至 0.53，保持背景和声音不变。请给我看第 42、46、49、50、51、75 帧修改前后的对比图，保留旧版，等我确认再导出修改版。

如果没有安装 Codex CLI，手动将以下配置合并到 Codex 的 `config.toml`，把路径改为本机实际位置后重启。两种方式选一种即可。

```toml
[mcp_servers.cutbrio]
command = 'D:\Tools\CutBrio\CutBrio.exe'
args = ["mcp"]
```

分享工程时用 O10 打包，保持工程、素材和清单在一起。ZIP 解压改变时间戳时，CutBrio 会核对打包素材的 SHA-256。

[命令行对照步骤](GUIDE.zh-CN.md) · [更多客户端配置](examples/mcp.json) · [批量操作 JSON](examples/edits.json)

| 想做什么 | 从这里开始 |
| --- | --- |
| 精剪与纠错 | [306 项操作](docs/编号调用.md)，支持试运行、版本核对、撤销和恢复 |
| 画面和动画 | [200 个特效](docs/特效.md)，支持关键帧、转场、画中画和蒙版 |
| 字幕与音效 | [300 套花字、80 个合成音效](docs/花字与音效.md)，Windows 安装包另附 12 个 MP3，支持 SRT 和外部录音 |
| 验收与交付 | [色彩处理](docs/色彩管理.md)、PNG 拼图、WAV、H.264/AAC MP4、解码校验 |

### 使用前请了解

- 当前面向 Windows x64，成片为 SDR BT.709。语音转写、模型服务与素材授权由调用方处理。
- 本机渲染与模型服务的数据使用范围不同。MCP 客户端能收到文件路径、画面和音频，连接云模型前请检查其数据设置。只连接可信客户端，只打开可信工程和媒体。
- Windows 安装包未签名，不含用户音效目录或个人配置。安装完成后剪辑可离线执行。

[v0.7.1 开发与构建](docs/开发.md) · [参与贡献](CONTRIBUTING.md) · [安全反馈](SECURITY.md) · [更新记录](CHANGELOG.md)

[v0.7.1 开源版](https://github.com/rongantang2/CutBrio/tree/v0.7.1)的原创代码采用 [GPL-3.0-only](LICENSE)，可商用。再分发须遵守许可证。详见[开源版第三方组件](THIRD_PARTY.md)。
