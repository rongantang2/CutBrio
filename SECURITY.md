# Security · 安全反馈

The current 0.7.x line receives security reports. Use the repository’s **Security → Report a vulnerability** option when available. If it is unavailable, open a minimal issue asking the maintainer for a private channel. Do not include exploit details, media files, credentials, full logs or private paths in a public issue.

CutBrio processes media through native libraries and the stdio MCP server inherits the user's file permissions. Run as a regular user, use trusted inputs and clients, and keep backups before editing. Model providers may receive data returned to their clients.

如发现安全问题，优先使用 GitHub 私密漏洞报告。入口不可用时只在 Issue 请求私密联系方式，切勿公开敏感信息。
