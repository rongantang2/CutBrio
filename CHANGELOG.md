# Changelog

## [0.8.6 · Windows x64](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.6-font01) — 2026-12-29

Build `086-font01` · [Download](https://github.com/rongantang2/CutBrio/releases/download/v0.8.6-font01/CutBrio-0.8.6-Setup-AI.zip) · [中文更新说明](README.zh-CN.md#086-更新)

- Choose from [30 bundled Chinese font faces](docs/media/cutbrio-fonts-086.png) across 17 families. Search by name or use case with `P10` and `kind=bundled_fonts`. Selected faces load on demand.
- Improve animated title rendering, Chinese line breaks and preview caching. Preserve template IDs and default font settings.
- Save local portrait profiles, preview beauty and color settings, and isolate a speaker from the background.
- Add hardware-assisted decoding and scaling on supported systems. Check the selected processing path in the export report.
- Review previews and audio with `smart_precheck`. Use `full_review=true` to check the encoded MP4 against the timeline and verify decoding.
- For Linux, see [v0.8.4](https://github.com/rongantang2/CutBrio/releases/tag/v0.8.4).

## 0.7.1

- Resume parallel downloads, verify archives, recover damaged caches and create a complete offline ZIP for local use.
- Check the engine before registering Codex. Provide installation guidance when libraries are missing.
- Verify packaged media against SHA-256 after extraction, including 0.7.0 O10 packages with the original manifest.
- Keep the first-edit example focused on the inset. Include a standalone Chinese prompt.

## 0.7.0

- New CutBrio branding, cutbrio_* MCP tools and the .cutbrio project extension. [Migration guide](docs/Migration.md).

- Edit multitrack projects from a CLI or stdio MCP session. Review a revision and export MP4, PNG or WAV.
- Add 300 animated title templates, 80 generated sounds, sound management and render caching. Retain 200 visual presets and 306 numbered calls.
- The public Windows x64 build uses a verified setup step for external media libraries. The Windows setup ZIP adds 12 MP3 cues. User folders and sound preferences are excluded.

首次公开版以 0.7.0 为基础。新增花字、合成音效、音效管理和渲染缓存，保留原有特效与编号操作。更新前备份工程。公开安装包首次使用需运行 Setup.cmd。
