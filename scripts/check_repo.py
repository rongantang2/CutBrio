"""Offline checks for the public source tree. Requires Python 3.12 and Git."""
from pathlib import Path
import ast, hashlib, json, re, subprocess, sys
from urllib.parse import unquote
ROOT = Path(__file__).resolve().parents[1]
files = subprocess.check_output(["git", "ls-files", "-z"],cwd=ROOT).decode("utf8").strip("\0").split("\0")
errors = []
for name in files:
    path = ROOT/name
    if name.startswith(("build/", "dist/", "resources/", "runtime/")) or path.suffix.lower() in {
            ".exe", ".dll", ".mp3", ".wav", ".mov", ".mp4", ".zip", ".aicut", ".cutbrio", ".key", ".pem", ".env"}:
        errors.append("unexpected file: "+name)
        continue
    if name == "docs/media/cutbrio-demo.png":
        if hashlib.sha256(path.read_bytes()).hexdigest() != "e82465d4f77a1c88717ce98b781268f2eeb97c1abe41d1cb2ddf1b6241e3eb02":
            errors.append("review demo cover: "+name)
        continue
    source = path.read_text("utf-8-sig")
    if re.search(r"(?i)([c-z]:[\\/]+users[\\/]+[^ /\\\r\n]+|gh[pousr]_[a-z0-9]{30,}|github_pat_[a-z0-9_]{50,}|sk-[a-z0-9_-]{32,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)",source):
        errors.append("review private data: "+name)
    if name.endswith(".py"):
        ast.parse(source, filename=name)
    if name.endswith(".json"):
        json.loads(source)
    if name.endswith(".md"):
        for link in re.findall(r"\]\(([^)]+)\)",source):
            rel = unquote(link.split("#")[0])
            if not rel or "://" in rel or rel.startswith("mailto:"):
                continue
            target = (path.parent/rel).resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                errors.append(f"{name}: {link}")
for name,count in [("catalog",306),("presets",200)]:
    if len(json.loads((ROOT/"cutbrio"/(name+".json")).read_text("utf8"))) != count:
        errors.append("unexpected count: "+name)
for need in ("LICENSE","README.md","README.zh-CN.md","THIRD_PARTY.md","Setup.cmd","接入Codex.cmd","生成离线包.cmd","SECURITY.md"):
    if need not in files:
        errors.append("not tracked: "+need)
if errors:
    sys.exit("\n".join(errors))
print(f"OK: {len(files)} tracked files, source syntax, JSON, local links, file and secret checks")
