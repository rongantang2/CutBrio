"""Register this installation with the user's Codex CLI after checking the engine."""
from pathlib import Path
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT/"CutBrio.exe"


def main():
    if subprocess.run([EXE, "doctor"]).returncode:
        sys.exit("请先运行 Setup.cmd 完成安装。 Run Setup.cmd first.")
    cli = shutil.which("codex.exe") or shutil.which("codex.cmd")
    if not cli:
        sys.exit("未找到 Codex CLI。请按 README.zh-CN.md 手动接入。\n"
                 f"Codex CLI missing. Add this to config.toml:\n[mcp_servers.cutbrio]\n"
                 f"command = {json.dumps(str(EXE), ensure_ascii=False)}\nargs = [\"mcp\"]")
    # Verify the CLI can read its config before any write. Do not log other servers.

    def current():
        result = subprocess.run([cli, "mcp", "list", "--json"], stdout=subprocess.PIPE,
                                check=True, timeout=30)
        return next((s for s in json.loads(result.stdout) if s["name"] == "cutbrio"), None)

    def matches(server):
        if not server or not server.get("enabled"):
            return False
        transport = server.get("transport") or {}
        return (transport.get("type") == "stdio" and transport.get("args") == ["mcp"]
                and Path(transport.get("command") or "") == EXE)

    server = current()
    if not matches(server):
        if server:
            print("已存在其他 cutbrio 配置。输入 YES 替换该项，其他输入取消。")
            if input("Replace existing cutbrio configuration? Type YES to proceed: ").strip() != "YES":
                sys.exit("已取消，原配置未修改。 Cancelled.")
        # Keep paths with spaces or shell metacharacters out of cmd.exe parsing.
        if cli.lower().endswith(".cmd") and any(c in str(EXE)+cli for c in '&|<>^%!()'):
            sys.exit("请按 README.zh-CN.md 手动设置此路径。 Use the manual configuration.")
        subprocess.run([cli, "mcp", "add", "cutbrio", "--", EXE, "mcp"], check=True, timeout=30)
        if not matches(current()):
            sys.exit("配置校验失败，请检查 README.zh-CN.md。 Check the Codex configuration.")
    print("接入配置已验证。重启 Codex 并新建对话，要求调用 cutbrio_doctor。")
    print("Configured. Restart Codex and ask it to call cutbrio_doctor in a new chat.")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Codex setup failed. See README.zh-CN.md. {error}")
