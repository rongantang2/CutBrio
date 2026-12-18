# CutBrio · 旧工程与自动化迁移

CutBrio 0.7.1 沿用原有工程数据库结构。新工程使用 `.cutbrio`。原来的 `.aicut` 文件可以直接读取。建议先在原工程旁另存一份，保留素材的相对目录结构。

将以下内容保存为同目录的 UTF-8 文件 `copy.json`，确保目标文件还不存在。

```json
{"output":"Demo.cutbrio"}
```

```powershell
.\CutBrio.exe inspect ".\Demo.aicut" --section summary
.\CutBrio.exe call P08 --project ".\Demo.aicut" --params '@copy.json'
.\CutBrio.exe inspect ".\Demo.cutbrio" --section summary
```

切换到 [CutBrio 的 MCP 配置](../README.zh-CN.md)，重启客户端。自定义脚本或已有 Skill 应同步更新工具前缀为 `cutbrio_`，可执行文件为 `CutBrio.exe`，环境变量前缀为 `CUTBRIO_`。如使用外部音效目录，请在新安装的音效设置中重新选择。不会自动移动旧素材。

### Existing projects

Open legacy projects directly or save a copy with P08. Put the JSON above in `copy.json` before running the commands. Keep the copy beside the original when paths are relative. Use a fresh output file. Update automation paths, MCP tool names, environment variables and any custom Skills, then restart the MCP client. No additional Skill is required.
