# CutBrio

**Teach your AI agent to edit in your style.**

Use your own Skills to tell Codex when to cut, how to style captions and where to add cutaways. Codex uses CutBrio to edit locally on Windows or Linux and gives you a multitrack timeline you can keep refining.

**[Recommended download · CutBrio v0.8.4 · Windows x64 + Linux x86_64 · 66.25 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/CutBrio-0.8.4-Unified-AI-Windows-Linux-x64.zip)** · [Installation guide](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.4) · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/SHA256SUMS.txt) · [简体中文](README.zh-CN.md)

Extract the entire ZIP and read **START_HERE.md**. Leave the nested media ZIP intact. Windows supports offline editing and an optional media extension. Linux first run needs Python 3.8+ and about 73 MB from Alpine. To prepare an offline cache see Linux/THIRD_PARTY.md. [FFmpeg 9.1 source / 对应源码](https://github.com/rongantang2/CutBrio/releases/download/v0.8.4/FFmpeg-9.1-Source.zip)

**New in 0.8.4** · Compare an export with its timeline using `audit`, enable `quality_guard` for frame-by-frame thumbnail checks on MP4 exports, and use `O10` to create a verified ZIP with the project and its media. MCP returns complete results by default.

Single-face smoothing and slimming run locally. Both are opt-in, adjustable independently from 0 to 100, and start at 42 and 21 respectively. Check beauty.available in doctor. On Linux these effects also need glibc 2.28+, libstdc++, EGL and GLESv2.

The v0.8.4 editor is free to use and closed source. See the package for terms and third-party notices. **[v0.7.1 is the final open-source release](https://github.com/rongantang2/CutBrio/releases/tag/v0.7.1)**. This repository preserves the previously published code and documentation. GitHub's automatic v0.8.4 source archives contain release notes and checksums only.

[![Codex edits three space images to music in CutBrio](docs/media/cutbrio-demo.png)](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)

**[Download the 39-second demo](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)** · 1080p · MP4

See a Codex editing session recorded on 0.5.0 with the product name updated, then explore animated titles and sound previews in CutBrio 0.7.0.

> At frame 50, turn the inset into an ellipse and slowly zoom in. Show me six frames around the cut before you export.

CutBrio gives Codex and other MCP clients tools to inspect footage, edit a multitrack timeline, review frames and render locally. Every edit produces a project revision you can revisit. Use the same operations from a terminal without a model.

### Try it or connect Codex

Run the command for your system from the extracted folder. Use start for a temporary session. For a persistent Codex installation replace start with `configure --client codex`. Add `--replace` only to switch an existing service. Restart Codex and call cutbrio_doctor in a new session.

**Windows PowerShell**

~~~powershell
.\Windows\CutBrio.exe start
~~~

**Linux**

~~~sh
sh ./Linux/cutbrio.sh start
~~~

Ask Codex to run `cutbrio_demo` in a fresh Trial directory. Try asking the agent to inspect `Trial\Demo.cutbrio`, add a title for the first second, and return a contact sheet before rendering. [Other MCP clients](examples/mcp.json) · [Tool examples](docs/调用.md)

| Task | Tools and examples |
| --- | --- |
| Edit | [306 numbered operations](cutbrio/catalog.json), batch edits, revision checks, undo and redo |
| Composite | [200 visual presets](docs/特效.md), keyframes, masks and transitions |
| Caption and mix | [300 animated title templates and 80 synthesized sounds](docs/花字与音效.md), 12 extra MP3 cues on both platforms, SRT, mixing and pitch shift |
| Review and deliver | Frame grids, WAV previews, H.264/AAC MP4, full decode check, timeline audit, verified project ZIP |

### Scope and privacy

CutBrio 0.8.4 targets Windows x64 and Linux x86_64 and SDR BT.709 output. It runs as a CLI or a local stdio MCP server. Bring your own agent, transcripts and licensed media. Editing works offline after setup. The Windows build is unsigned.

The MCP server runs with your file permissions. Tools may return local paths, images and audio to the calling client. Check the client's data policy before working with sensitive footage. Use only trusted files and projects.

[中文手册](GUIDE.zh-CN.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

The [v0.7.1 editor source](https://github.com/rongantang2/CutBrio/tree/v0.7.1) is available under [GPL-3.0-only](LICENSE). Commercial use is permitted under its terms. See the [open-source build guide](docs/Build.md) and [v0.7.1 third-party notices](THIRD_PARTY.md).
