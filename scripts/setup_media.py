"""Install only pinned shared libraries. All network access is explicit at setup."""
from pathlib import Path
import argparse, hashlib, os, shutil, subprocess, sys, tempfile, zipfile

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "runtime" / "engine"
SYSTEM = Path(os.environ["WINDIR"]) / "System32"
ARCHIVES = {
    "gyan.7z": (
        {"6bc6f09cd4379ed914489728044c1e0115861a9d47f7a1c07d71b8bec02708d7"},
        "GyanD/codexffmpeg", "770807298", "9.1/ffmpeg-9.1-full_build-shared.7z",
        ("avcodec-63.dll", "avformat-63.dll", "avutil-61.dll", "swresample-7.dll", "swscale-10.dll")),
    "bt.zip": (
        {"23ef0844f2fcf952eac50a7cdf34e374be8afd83a080d42c2c2006dabe30f385",
         "218c42a98673874def81eca896f457c262983ba369f2caccc9e6e089ea1bfb93"},
        "FFmpeg-Builds/FFmpeg-Builds", "895797969",
        "autobuild-2026-12-17-12-44/ffmpeg-n9.1-54-gc04ebf51dc-win64-gpl-shared-9.1.zip",
        ("avfilter-12.dll", "avdevice-63.dll"))
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(cache, name, offline):
    hashes, repo, asset, suffix, _ = ARCHIVES[name]
    path = cache / name
    if path.exists():
        if digest(path) not in hashes:
            raise ValueError(f"SHA-256 mismatch. Check the file before retrying: {path}")
        return path
    if offline:
        raise FileNotFoundError(path)
    for url in (f"https://api.github.com/repos/{repo}/releases/assets/{asset}",
                f"https://github.com/{repo}/releases/download/{suffix}"):
        print("Downloading", url, flush=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            part = Path(tmp) / name
            result = subprocess.run([SYSTEM/"curl.exe", "-q", "--fail", "--location",
                "--proto", "=https", "--connect-timeout", "20", "--max-time", "7200",
                "-H", "Accept: application/octet-stream", "-o", part, url])
            if result.returncode == 0 and digest(part) in hashes:
                part.rename(path)
                return path
    raise RuntimeError(f"Cannot verify {name}. See docs/Install.md for manual setup.")


def setup(cache, offline):
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ENGINE) as tmp:
        stage = Path(tmp)
        for name, (*_, libraries) in ARCHIVES.items():
            archive = fetch(cache, name, offline)
            print("Extracting verified archive:", name, flush=True)
            if name == "gyan.7z":
                prefix = "ffmpeg-9.1-full_build-shared/bin/"
                subprocess.run([SYSTEM/"tar.exe", "-xf", archive, "-C", stage,
                                "--strip-components", "2", *[prefix+n for n in libraries]], check=True)
            else:
                with zipfile.ZipFile(archive) as z:
                    for lib in libraries:
                        item, = [p for p in z.namelist() if p.endswith("/bin/"+lib)]
                        with z.open(item) as src, (stage/lib).open("xb") as dst:
                            shutil.copyfileobj(src, dst)
            if not all((stage/n).is_file() for n in libraries):
                raise RuntimeError("Missing library in " + name)
        for lib in stage.glob("*.dll"):
            lib.replace(ENGINE/lib.name)
    subprocess.run([ROOT/"CutBrio.exe", "doctor"], cwd=ROOT, check=True)
    print("CutBrio is ready. Setup downloads are cached in", cache)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, default=ROOT/"build"/"native050")
    p.add_argument("--offline", action="store_true", help="Only use verified files in --cache")
    args = p.parse_args()
    try:
        setup(args.cache.resolve(), args.offline)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as e:
        sys.exit(f"Setup failed: {e}")
