"""Build the standalone CPU field kernels. No FFmpeg SDK required."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def build(zig, target):
    target.mkdir(exist_ok=True, parents=True)
    subprocess.run([zig, "cc", "-target", "x86_64-windows-gnu", "-std=c17", "-O3", "-s",
                    "-fno-sanitize=undefined", "-shared", ROOT/"native/fx.c",
                    "-o", target/"CutBrioFX.dll"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--zig", type=Path, default=ROOT/"build/native050/compiler/ziglang/zig.exe")
    parser.add_argument("--out", type=Path, default=ROOT/"runtime/engine")
    args = parser.parse_args()
    build(args.zig.resolve(), args.out.resolve())
