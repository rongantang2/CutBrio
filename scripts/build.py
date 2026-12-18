"""Build a self-contained Windows x64 directory from editable source, then ZIP it."""
import argparse
import hashlib
import lzma
import tarfile
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
from importlib.metadata import distribution

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cutbrio import VERSION


def copy(source, dest):
    dest.parent.mkdir(exist_ok=True, parents=True)
    shutil.copy2(source, dest)


def copy_python(folder):
    # Use the standard Windows CPython 3.12 layout. Never copy site-packages.
    python = Path(sys.base_prefix)
    for name in ("python.exe", "python312.dll", "python3.dll", "LICENSE.txt",
                 "vcruntime140.dll", "vcruntime140_1.dll"):
        copy(python/name, folder/name)
    for file in (python/"DLLs").iterdir():
        if file.suffix.lower() not in (".dll", ".pyd"):
            continue
        if file.name.startswith(("_test", "_ctypes_test", "tcl", "tk", "_tkinter")):
            continue
        # The offline application uses CPython's built-in SHA-2 and no TLS.
        if file.name.startswith(("libcrypto", "libssl", "_hashlib", "_ssl")):
            continue
        copy(file, folder/"DLLs"/file.name)
    skip = {"site-packages", "__pycache__", "test", "tests", "tkinter", "idlelib",
            "turtledemo", "ensurepip", "lib2to3", "venv", "__phello__", "pydoc_data"}
    for base, dirs, files in os.walk(python/"Lib"):
        dirs[:] = [d for d in dirs if d not in skip]
        for name in files:
            if name.endswith(".py") and name!="turtle.py":
                path = Path(base)/name
                copy(path, folder/path.relative_to(python))


def build(target, ff, include_factory=False):
    # Raster primitives + font engine only. FFmpeg already handles media codecs.
    pillow = distribution("Pillow")
    lib = target/"runtime"/"python"/"Lib"/"site-packages"
    if not pillow.files:
        raise RuntimeError("Pillow distribution metadata missing")
    for entry in pillow.files:
        if entry.parts[0] == "PIL" and (entry.suffix == ".py" or entry.name.startswith(("_imaging.", "_imagingft."))):
            copy(entry.locate(), lib/entry)
        if (entry.parts[0].lower().startswith("pillow-") and entry.parts[0].endswith(".dist-info")
                and entry.name not in ("direct_url.json","INSTALLER","REQUESTED")):
            copy(entry.locate(), lib/entry)
    for pattern in ("app.py", "LICENSE", "*.md", "*.cmd", "requirements.txt", ".gitignore", ".gitattributes",
                    "cutbrio/**/*.py", "cutbrio/*.json", "cutbrio/tables/*.cube", "windows/*.cs", "native/*.c", "native/*.h", "scripts/*.py", "scripts/factory.json", "examples/*.json",
                    "tests/**/*.py", "docs/**/*.md", "docs/media/cutbrio-demo.png"):
        for file in ROOT.glob(pattern):
            copy(file, target/file.relative_to(ROOT))
    # Ship only the local factory pack, never user additions or settings.
    from cutbrio.cues import files, FACTORY
    for file in (files(FACTORY) if include_factory else ()):
        copy(file, target/file.relative_to(ROOT))
    copy_python(target/"runtime"/"python")
    for name in ("CutBrioFX.dll", "CutBrioCore.dll", "CutBrioRender.dll", "LICENSE", "README.txt", "FILTER-LICENSE.txt"):
        copy(ff/name, target/"runtime"/"engine"/name)
    for stem in ("avutil","avformat","avcodec","avdevice","avfilter","swscale","swresample"):
        dll, = ff.glob(stem+"-*.dll")
        copy(dll,target/"runtime"/"engine"/dll.name)
    compiler = Path(os.environ["WINDIR"])/"Microsoft.NET"/"Framework64"/"v4.0.30319"/"csc.exe"
    exe = target/"CutBrio.exe"
    subprocess.run([compiler, "/nologo", "/optimize+", "/platform:x64", "/target:exe",
                    "/out:"+str(exe), target/"windows"/"Launcher.cs"], check=True)
    settings=target/"音效设置.exe"
    subprocess.run([compiler,"/nologo","/platform:x64","/optimize+","/target:winexe","/codepage:65001",
                    "/r:System.Windows.Forms.dll","/r:System.Drawing.dll","/r:System.Web.Extensions.dll",
                    "/out:"+str(settings),target/"windows"/"SoundSettings.cs"],check=True)
    env = os.environ.copy()
    env["CUTBRIO_SOUNDS"]=str(target/"resources"/"sounds"/"user")
    subprocess.run([settings,"--check"],check=True,env=env,cwd=target,timeout=30)
    env["CUTBRIO_COLOR"] = "cpu"
    subprocess.run([exe, "doctor"], check=True, env=env, cwd=target)
    for suite in ("native", "editor", "catalog", "results", "color", "performance", "presets", "lettering", "onboarding"):
        subprocess.run([target/"runtime"/"python"/"python.exe", "-I", "-B", "-X", "utf8",
                        target/"tests"/f"test_{suite}.py"], check=True, env=env, cwd=target)
    if any(p.name.lower() in {"ffmpeg.exe", "ffprobe.exe"} for p in target.rglob("*.exe")):
        raise ValueError("unexpected external media executable")



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine-dir", type=Path, default=ROOT/"runtime"/"engine")
    parser.add_argument("--out", type=Path, default=ROOT/"dist")
    parser.add_argument("--include-factory", action="store_true", help="Local builds only: include rights-cleared factory sounds")
    parser.add_argument("--no-zip", action="store_true")
    parser.add_argument("--xz", action="store_true", help="also compress the same package as tar.xz")
    args = parser.parse_args()
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.maxsize < 2**32:
        raise SystemExit("Requires 64-bit CPython 3.12 for Windows")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    stem = f"CutBrio-{VERSION}-windows-x64"
    name, attempt = stem, 1
    while any((out/(name+ext)).exists() for ext in ("", ".zip", ".tar.xz")):
        attempt += 1
        name = f"{stem}-{attempt}"
    target = out/name
    with tempfile.TemporaryDirectory(dir=out, prefix="stage-") as temp:
        staged = Path(temp)/name
        build(staged, args.engine_dir.resolve(), args.include_factory)
        # Windows graphics drivers may keep a handle open on the tested directory.
        try:
            staged.rename(target)
        except PermissionError:
            shutil.copytree(staged, target)
    print(target, flush=True)
    if not args.no_zip:
        archive = out/(name+".zip")
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as z:
            for file in sorted(target.rglob("*")):
                if file.is_file():
                    z.write(file, file.relative_to(out))
        with archive.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        print(archive, digest, flush=True)
    if args.xz:
        archive = out/(name+".tar.xz")
        filters = [{"id":lzma.FILTER_X86}, {"id":lzma.FILTER_LZMA2,"preset":6}]
        with lzma.open(archive, "xb", filters=filters) as stream:
            with tarfile.open(mode="w|",fileobj=stream) as tar:
                tar.add(target,arcname=name)
        print(archive, flush=True)


if __name__ == "__main__":
    main()
