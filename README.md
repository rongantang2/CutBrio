# CutBrio

**Teach your AI agent to edit in your style.**

Use your own Skills to tell Codex when to cut, how to style captions and where to add cutaways. Codex uses CutBrio to edit locally on Windows and gives you a multitrack timeline you can keep refining.

**[Download CutBrio 0.8.6 · Windows x64 · 285.31 MB](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/CutBrio-0.8.6-Setup-AI.zip)** · [Release notes](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.6-font01) · [SHA-256](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/SHA256SUMS.txt) · [简体中文](README.zh-CN.md)

### What's new in 0.8.6

- **30 Chinese font faces from 17 families.** Choose Source Han Sans, Source Han Serif, Smiley Sans, LXGW WenKai and more for captions and animated titles. CutBrio loads fonts on demand without installing them in Windows. Existing projects keep their font settings. [Compare all 30 faces](docs/media/cutbrio-fonts-086.png)
- **Clearer animated titles.** Improved small type, line breaks around Chinese punctuation and decorative details. All 300 template IDs remain available. Check wrapping and decoration when rendering older projects.
- **Portrait editing and review.** Save local beauty and color profiles, cut out a speaker and use hardware decoding and scaling on supported systems. Use `smart_precheck` for project previews and audio, then `full_review=true` to check the exported MP4.

> Try asking your agent to use Source Han Sans Medium for captions and Smiley Sans for question cards, then show two full-size previews to check glyphs and line breaks before export.

This release ships for Windows x64. Linux users can still download the [0.8.4 multiplatform package](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.4). The editor is free to use and closed source. See the package for terms and notices. [FFmpeg 9.1 source](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/FFmpeg-9.1-Source.zip) · [Final open-source release v0.7.1](https://github.com/rongantang2/CutBrio/releases/tag/v0.7.1)

[![Codex edits three space images to music in CutBrio](docs/media/cutbrio-demo.png)](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)

**[Download the 39-second demo](https://github.com/rongantang2/CutBrio/releases/download/v0.7.0/CutBrio-0.7.0-demo.mp4)** · 1080p · MP4

See a Codex editing session recorded on 0.5.0 with the product name updated, then explore animated titles and sound previews in CutBrio 0.7.0.

> At frame 50, turn the inset into an ellipse and slowly zoom in. Show me six frames around the cut before you export.

CutBrio gives Codex and other MCP clients tools to inspect footage, edit a multitrack timeline, review frames and render locally. Every edit produces a project revision you can revisit. Use the same operations from a terminal without a model.

### Try it or connect Codex

Extract the full ZIP into a new folder and leave the inner media ZIP intact. Read **README.md** inside the package. For a temporary session, open PowerShell in the extracted folder and run

~~~powershell
.\CutBrio.exe start
~~~

To install and connect Codex, run `.\CutBrio.exe configure --client codex`. Add `--replace` only when switching an existing connection. Refresh the tools or restart the client. In a new session, call `cutbrio_doctor` and check that `build` is `086-font01`.

Query `P10` with `{"kind":"bundled_fonts"}` and pass the chosen `file` to `style.font` on a caption or title. Use the same font library on other computers that open the project.

Ask Codex to run `cutbrio_demo` in a fresh Trial directory. Try asking the agent to inspect `Trial\Demo.cutbrio`, add a title for the first second, and return a contact sheet before rendering. [Other MCP clients](examples/mcp.json) · [Tool examples](docs/调用.md)

| Task | Tools and examples |
| --- | --- |
| Edit | [306 numbered operations](cutbrio/catalog.json), batch edits, revision checks, undo and redo |
| Composite | [200 visual presets](docs/特效.md), keyframes, masks and transitions |
| Caption and mix | [300 animated title templates and 80 synthesized sounds](docs/花字与音效.md), 12 extra MP3 cues on Windows, SRT, mixing and pitch shift |
| Review and deliver | Frame grids, WAV previews, H.264/AAC MP4, full decode check, timeline audit, verified project ZIP |

### Scope and privacy

CutBrio 0.8.6 targets Windows x64. It runs as a CLI or a local stdio MCP server. Bring your own agent, transcripts and licensed media. Editing works offline after setup. The Windows build is unsigned.

The MCP server runs with your file permissions. Tools may return local paths, images and audio to the calling client. Check the client's data policy before working with sensitive footage. Use only trusted files and projects.

[中文手册](GUIDE.zh-CN.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

The [v0.7.1 editor source](https://github.com/rongantang2/CutBrio/tree/v0.7.1) is available under [GPL-3.0-only](LICENSE). Commercial use is permitted under its terms. See the [open-source build guide](docs/Build.md) and [v0.7.1 third-party notices](THIRD_PARTY.md).
