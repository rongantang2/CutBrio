# CutBrio

**把你的剪辑习惯写进 Skill，让 AI 剪出你的风格。**

从哪里切镜头、字幕怎么排，到什么时候插入配图，你都可以在自己的 Skill 里设定。Codex 根据这些规则调用 CutBrio，在 Windows 本地完成剪辑，保留可继续修改的多轨工程。

**[下载 CutBrio 0.8.6 · Windows x64 · 285.31 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/CutBrio-0.8.6-Setup-AI.zip)** · [版本说明](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.6-font01) · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/SHA256SUMS.txt) · [English](README.md)

### 0.8.6 更新

- **30 款中文字体，来自 17 个家族。** 字幕和花字可选思源黑体、思源宋体、得意黑、霞鹜文楷等。按需加载，无需安装到系统。未指定新字体的工程沿用原字体设置。[查看同字号样张](docs/media/cutbrio-fonts-086.png)
- **花字排版更清楚。** 优化小字号边缘、中文标点换行和装饰细节。保留 300 套模板的编号，旧工程重新渲染时请核对换行和装饰。
- **口播剪辑与审片。** 可在本机保存人物美颜和调色设置，支持人像抠图。在支持的硬件上可加速解码和画面缩放。用 `smart_precheck` 集中查看工程预览和音频，用 `full_review=true` 在正式导出时检查成片。

> 试试这样告诉 AI：“正文字幕用思源黑体 Medium，提问卡用得意黑。先给我看两张原尺寸预览，确认没有缺字或换行问题后再导出。”

本版提供 Windows x64 安装包。Linux 用户可继续使用 [0.8.4 双平台版](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.4)。编辑器免费使用、闭源，许可与第三方声明见包内文件。[FFmpeg 9.1 对应源码](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/FFmpeg-9.1-Source.zip) · [最后一个开源版本 v0.7.1](https://github.com/rongantang2/CutBrio/releases/tag/v0.7.1)

[![一句话让 AI 剪片，三张图加一段音乐](docs/media/cutbrio-demo.png)](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)

**[下载 39 秒宣传片](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)** · 1080p · MP4

前半段是 Codex 剪出《逐光》的 0.5.0 实录，画面中的产品名已更新。后半段展示 CutBrio 0.7.0 的花字和音效试听。

> 把第 50 帧之后的画中画改成椭圆，逐渐放大。给我看剪点前后六帧，等我确认再导出。

Codex 等 MCP 客户端负责理解要求和选择剪法。CutBrio 在本机执行操作、保存版本、返回画面和音频，最后导出视频。也可直接用命令行。无需 CutBrio 账号或独立剪辑窗口。

### 试剪与接入

完整解压 ZIP 到新目录，保留内部媒体 ZIP。先读包内 **README.md**，再从解压目录打开 PowerShell。临时试用可运行

~~~powershell
.\CutBrio.exe start
~~~

要固定安装并接入 Codex，运行 `.\CutBrio.exe configure --client codex`。确认要替换旧连接时再加 `--replace`。刷新工具或重启客户端，在新会话中调用 `cutbrio_doctor`，核对 `build` 为 `086-font01`。

用 `P10` 查询 `{"kind":"bundled_fonts"}`，把选中字款的 `file` 填入字幕或花字的 `style.font`。共享工程时，另一台电脑也应使用相同的字体库。

> 请先调用 cutbrio_doctor，确认 CutBrio 已就绪。用 cutbrio_demo 在当前目录新建“试剪”工程，检查时间线。从第 50 帧开始，把画中画改成椭圆，在 36 帧内将缩放从 0.32 平滑增至 0.53，保持背景和声音不变。请给我看第 42、46、49、50、51、75 帧修改前后的对比图，保留旧版，等我确认再导出修改版。

分享工程时用 O10 打包，保持工程、素材和清单在一起。ZIP 解压改变时间戳时，CutBrio 会核对打包素材的 SHA-256。

[命令行对照步骤](GUIDE.zh-CN.md) · [更多客户端配置](examples/mcp.json) · [批量操作 JSON](examples/edits.json)

| 想做什么 | 从这里开始 |
| --- | --- |
| 精剪与纠错 | [306 项操作](docs/编号调用.md)，支持试运行、版本核对、撤销和恢复 |
| 画面和动画 | [200 个特效](docs/特效.md)，支持关键帧、转场、画中画和蒙版 |
| 字幕与音效 | [300 套花字、80 个合成音效](docs/花字与音效.md)，Windows 包另附 12 个 MP3，支持 SRT 和外部录音 |
| 验收与交付 | [色彩处理](docs/色彩管理.md)、PNG 拼图、WAV、H.264/AAC MP4、解码校验、成片审片和工程归档 |

### 使用前请了解

- 输出色彩以工程预检和实际导出参数为准。语音转写、模型服务与素材授权由调用方处理。
- 本机渲染与模型服务的数据使用范围不同。MCP 客户端能收到文件路径、画面和音频，连接云模型前请检查其数据设置。只连接可信客户端，只打开可信工程和媒体。
- Windows 安装包未签名，不含用户音效目录或个人配置。安装完成后剪辑可离线执行。

[v0.7.1 开发与构建](docs/开发.md) · [参与贡献](CONTRIBUTING.md) · [安全反馈](SECURITY.md) · [更新记录](CHANGELOG.md)

[v0.7.1 开源版](https://github.com/rongantang2/CutBrio/tree/v0.7.1)的原创代码采用 [GPL-3.0-only](LICENSE)，可商用。再分发须遵守许可证。详见[开源版第三方组件](THIRD_PARTY.md)。
