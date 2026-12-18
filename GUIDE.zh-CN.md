# CutBrio 操作手册

新增 [300 个花字模板和 80 个合成音效](docs/花字与音效.md)。可独立添加音频文件，双击 **音效设置.exe** 管理和试听外部音效包。Git 源码不含用户录音。示例见 [headline.json](examples/headline.json)。

保留 306 条编号操作和 [200 个特效及参数说明](docs/特效.md)。可用 `.\CutBrio.exe presets` 查看清单。特效使用内置 CPU 模块，工程保存实例、时段和参数。

0.7.0 在 CutBrio 进程内加载 FFmpeg 共享库，导入、解码、合成、音频处理和导出均无需启动 ffmpeg.exe 或 ffprobe.exe。沿用 0.4.0 的[色彩转换规则](docs/色彩管理.md)。导入阶段不转码。HLG、PQ 各使用一张查找表，杜比视界 8.1、8.4 默认读取兼容基层。视频输出为 SDR BT.709。预览时若旧 HDR 代理缺少匹配的色彩标记，软件会改读原片。

建议在同一 MCP 会话中批量编辑、抽帧和复查。常规时间线允许复用相同的 PNG、拼图和预览 MP4，进程内最多保留 32 MiB 的预览数据。正式 MP4 每次重新渲染，默认仍为 x264 medium、CRF 18。详见[加速范围和测速方法](docs/开发.md#性能验证)。

[306 个编号的调用指南](docs/编号调用.md) · [逐项 JSON 示例](cutbrio/catalog.json) · [可直接执行的批次](examples/numbered.json) · [开发和打包](docs/开发.md)

一个给大模型操作的本地多轨剪辑工具。调用方选择素材、决定剪法和检查成片。CutBrio 负责保存工程、执行操作、交回画面和声音、导出文件。没有编辑器窗口、模型权重、账户或云服务。

**想自己改软件，直接打开 [cutbrio](cutbrio/) 里的 Python 文件。** 便携包中的 `CutBrio.exe` 只负责启动旁边的 `app.py`。修改后保存，下一条命令就使用新代码。常驻 MCP 进程需重启。媒体接口在 [native.py](cutbrio/native.py) 和 [core.c](native/core.c)，C 代码的重新编译步骤见开发文档。要改启动器，源文件在 [windows/Launcher.cs](windows/Launcher.cs)。[修改与构建](docs/开发.md)提供一个能直接试的改法。

## 跑一次完整流程

首次使用请先完成 [Windows 安装](docs/Install.md)。双击 **运行自检.cmd** 可生成一组本地测试素材、可继续修改的 `Demo.cutbrio`、`frame.png` 和 `Demo.mp4`。直接运行 exe 不带参数会打印命令帮助。请使用工程副本测试升级，旧程序无法正确渲染新版本图层和效果。

也可在解压目录打开 PowerShell 运行下列命令。选用尚未创建过的示例目录，工具会拒绝覆盖已有输出。

```powershell
.\CutBrio.exe doctor
.\CutBrio.exe demo ".\试剪"
.\CutBrio.exe inspect ".\试剪\Demo.cutbrio" --section clips
.\CutBrio.exe review ".\试剪\Demo.cutbrio" ".\试剪\改前.png" '[42,46,49,50,51,75]'
.\CutBrio.exe edit ".\试剪\Demo.cutbrio" "@examples/edits.json" --expected 2 --request change-01
.\CutBrio.exe review ".\试剪\Demo.cutbrio" ".\试剪\改后.png" '[42,46,49,50,51,75]'
.\CutBrio.exe export ".\试剪\Demo.cutbrio" ".\试剪\改后.mp4"
.\CutBrio.exe verify ".\试剪\改后.mp4"
```

[示例操作](examples/edits.json)在第 50 帧切开画中画，给后半段加椭圆蒙版和缩放动画，恢复第二段原有色彩和方向。修改前的工程版本仍可读取。测试不依赖私人素材。

## 接入模型

新入口 `cutbrio_catalog` 按编号查询示例与执行方式，`cutbrio_call` 运行一个编号。传给 `cutbrio_edit` 的数组可以混用原命令和标为 `batch=true` 的编号。模型无需加载完整设计稿。使用相同路径升级后重启 MCP 服务即可。

本地 MCP 客户端以标准输入输出启动 `CutBrio.exe mcp`。实际路径换成你解压的位置。下面为两种常见配置写法，选用与宿主匹配的一种。

```toml
[mcp_servers.cutbrio]
command = 'D:\Tools\CutBrio\CutBrio.exe'
args = ["mcp"]
```

```json
{
  "mcpServers": {
    "cutbrio": {
      "command": "D:/Tools/CutBrio/CutBrio.exe",
      "args": ["mcp"]
    }
  }
}
```

使用绝对路径。调用 `cutbrio_tools` 查看可用操作，再传 `{"op":"place"}` 等获取必填字段和默认值。`cutbrio_edit` 一次能接收多条操作。`cutbrio_review` 将指定帧合成一张图，`cutbrio_export` 可以交回单帧、声音、局部视频或完整成片。小于 2,000,000 字节的 PNG、WAV 随 MCP 结果一并返回，其他情况返回本地路径。客户端需要能访问相同的文件系统和相应媒体类型。只把进程接给可信客户端，文件访问沿用当前用户权限。

## 当前可用范围

| 类别 | 实现 |
|---|---|
| 工程 | SQLite 独立工程、原子批量编辑、试运行、版本检查、重复请求保护、撤销、重做、历史恢复和差异 |
| 媒体与时间线 | 单文件或目录导入、重连、轨道、标记、追加、插入、覆盖、切分、移动、复制、替换、删除、波纹、滚动、滑移、滑动、音画分离、变速、倒放 |
| 合成与动画 | 多层画面、裁剪、缩放、旋转、镜像、透明度、椭圆蒙版、描边、色键、叠化、调色、画面和增益关键帧 |
| 音频与字幕 | 混音、增益、声像、淡入淡出、均衡、压缩、降噪、变调、标题、中文样式、UTF-8 SRT 导入导出 |
| 检查和输出 | 素材取样、画面拼图、指定帧 PNG、48 kHz 双声道 WAV、区间预览、H.264 + AAC MP4、全片解码校验 |

[原有入口](docs/调用.md)保留，运行 CutBrio.exe --help 查看全部可用命令。306 个编号分为 223 个可批量编辑操作、27 个只读查询和 56 个工程、任务、文件等服务。命令行和 MCP 共用同一组实现。[原始设计](剪辑操作指令体系.md)中的每个编号均有调用示例。部分算法、参数选项和返回字段采用精简实现，具体范围见[版本说明](docs/编号调用.md)。

### 使用边界

- 多序列共享媒体池，整数帧率 1–120。视频同轨须无重叠，多层用不同轨。常规工程按绝对路径引用原片，迁移时可用 O10 导出相对路径归档。已导入的字幕内容保存在工程内。
- HDR 转换默认使用 CPU。长片、反向播放、大量并行输入会增加内存和等待时间。超长编辑批次可通过 MCP 或 JSON 文件传入。部分转场与效果需要从片段起点解码。
- 普通字幕由系统字体和 ASS 排版，默认微软雅黑。高级合成使用 Pillow 的 CPU 路径，字形、抗锯齿、透明边界可能有差异。面向普通 SDR，未提供 HDR 母版制作、第三方插件或 PR/AE 原生工程互导。
- `verify` 检查媒体流能否解码。画面和声音是否符合剪辑要求由调用方判断。只打开受信任的工程和本地素材。

## 开发和分发

独立 Git 目录只包含程序、测试、构建脚本、示例与文档。压缩包及运行库由 Git 忽略。纯源码的启动方式、如何重新打包以及第三方运行库说明见 [开发文档](docs/开发.md)。
