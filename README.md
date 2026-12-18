# CutBrio

**Teach your AI agent to edit in your style.**

Use your own Skills to tell Codex when to cut, how to style captions and where to add cutaways. Codex uses CutBrio to edit locally on Windows and gives you a multitrack timeline you can keep refining.

**[Recommended · Windows x64 offline ZIP · 42.2 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-windows-x64-offline.zip)** · [Matching source](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-offline-source.zip) · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/SHA256SUMS-offline.txt)

Includes FFmpeg 9.1 for local editing. HDR conversion uses the CPU. For libplacebo GPU color processing or additional codecs, choose the [online installer](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-windows-x64-setup.zip). Codex login and model services may require a connection.

[简体中文](README.zh-CN.md) · [Setup & offline install](docs/Install.md) · [Build from source](docs/Build.md)

[![Codex edits three space images to music in CutBrio](docs/media/cutbrio-demo.png)](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)

**[Download the 39-second demo](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)** · 1080p · MP4

See a Codex editing session recorded on 0.5.0 with the product name updated, then explore animated titles and sound previews in CutBrio 0.7.0.

> At frame 50, turn the inset into an ellipse and slowly zoom in. Show me six frames around the cut before you export.

CutBrio gives Codex and other MCP clients tools to inspect footage, edit a multitrack timeline, review frames and render locally. Every edit produces a project revision you can revisit. Use the same operations from a terminal without a model.

### Try it on generated footage

1. Download the [offline ZIP](https://github.com/rongantang2/CutBrio/releases/download/v0.7.1/CutBrio-0.7.1-windows-x64-offline.zip), verify it and extract the entire folder to a writable location.
2. Run **运行自检.cmd** to generate a local video and preview image. No separate Python or FFmpeg installation is needed.
3. Open PowerShell in the extracted directory. Choose a fresh output folder.

```powershell
.\CutBrio.exe doctor
.\CutBrio.exe demo ".\Trial"
.\CutBrio.exe edit ".\Trial\Demo.cutbrio" "@examples/edits.json" --expected 2 --request change-01
.\CutBrio.exe review ".\Trial\Demo.cutbrio" ".\Trial\cut.png" '[42,46,49,50,51,75]'
.\CutBrio.exe export ".\Trial\Demo.cutbrio" ".\Trial\edited.mp4"
.\CutBrio.exe verify ".\Trial\edited.mp4"
```

Open `Trial\cut.png` to inspect the cut. Compare `Demo.mp4` with `edited.mp4`. The [edit list](examples/edits.json) turns the inset into an ellipse at frame 50 and animates its scale while preserving the background.

### Connect Codex

Use MCP or the CLI directly, with or without your own Skills. No separate Skill installation is required. [Migrating existing projects](docs/Migration.md).

Double-click **接入Codex.cmd** to run the installation check and register the server via Codex CLI. Restart Codex, start a new chat and ask it to call `cutbrio_doctor`. Without Codex CLI, merge the following into `config.toml` instead, using the actual absolute path, then restart the client.

```toml
[mcp_servers.cutbrio]
command = 'D:\Tools\CutBrio\CutBrio.exe'
args = ["mcp"]
```

Try asking the agent to inspect `Trial\Demo.cutbrio`, add a title for the first second, and return a contact sheet before rendering. [Other MCP clients](examples/mcp.json) · [Tool examples](docs/调用.md)

| Task | Tools and examples |
| --- | --- |
| Edit | [306 numbered operations](cutbrio/catalog.json), batch edits, revision checks, undo and redo |
| Composite | [200 visual presets](docs/特效.md), keyframes, masks and transitions |
| Caption and mix | [300 animated title templates and 80 synthesized sounds](docs/花字与音效.md), 12 extra MP3 cues in the Windows release, SRT, mixing and pitch shift |
| Review and deliver | Frame grids, WAV previews, H.264/AAC MP4, full decode check |

### Scope and privacy

CutBrio 0.7.1 targets Windows x64 and SDR BT.709 output. It runs as a CLI or a local stdio MCP server. Bring your own agent, transcripts and licensed media. Editing works offline after setup. The Windows build is unsigned.

The MCP server runs with your file permissions. Tools may return local paths, images and audio to the calling client. Check the client's data policy before working with sensitive footage. Use only trusted files and projects.

[中文手册](GUIDE.zh-CN.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

Original CutBrio code is available under [GPL-3.0-only](LICENSE). Commercial use is permitted under its terms. See [third-party notices](THIRD_PARTY.md).
