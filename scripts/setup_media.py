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


# Sizes refer to the pinned release URLs. Older verified caches remain usable.
SIZES = {"gyan.7z": 62725208, "bt.zip": 91994193}
BLOCK = 384 * 1024


def request(url, output, interval=None, resume=False):
    args = [SYSTEM/"curl.exe", "-q", "--fail", "--location", "--silent",
            "--proto", "=https", "--connect-timeout", "15", "--max-time",
            "55" if interval else "7200", "-H", "Accept: application/octet-stream",
            "-o", output, "-w", "%{http_code}\n%{url_effective}"]
    if interval:
        args.extend(["--range", interval])
    if resume:
        args.extend(["--continue-at", "-"])
    if not interval:
        args.remove("--silent")
        args.append("--progress-bar")
    result = subprocess.run([*args, url], stdout=subprocess.PIPE)
    lines = result.stdout.decode("utf8", "replace").splitlines()
    if result.returncode or len(lines) != 2:
        raise OSError(f"curl failed ({result.returncode})")
    return lines


def pieces(url, path, size, work):
    from concurrent.futures import ThreadPoolExecutor, as_completed
    import threading
    # Resolve once. Never persist or log the signed redirect URL.
    status, source = request(url, os.devnull, "0-0")
    if status != "206":
        raise OSError("No range support")
    stopped = threading.Event()

    def part(lo):
        dst = work/str(lo)
        length = min(BLOCK, size-lo)
        if dst.exists() and dst.stat().st_size == length:
            return length
        temp = dst.with_suffix(".tmp")
        for _ in range(3):
            if stopped.is_set():
                return 0
            try:
                code, _ = request(source, temp, f"{lo}-{lo+length-1}")
                if code == "206" and temp.stat().st_size == length:
                    temp.replace(dst)
                    return length
            except OSError:
                pass
        raise OSError("Incomplete range")

    offsets = range(0, size, BLOCK)
    done = 0
    with ThreadPoolExecutor(max_workers=12) as pool:
        jobs = [pool.submit(part, i) for i in offsets]
        try:
            for job in as_completed(jobs):
                done += job.result()
                if done == size or done % (BLOCK * 8) == 0:
                    print(f"{path.stem}  {done/1e6:.1f}/{size/1e6:.1f} MB  {done*100//size}%", flush=True)
        finally:
            stopped.set()
            print()
    with path.open("wb") as dest:
        for i in offsets:
            with (work/str(i)).open("rb") as src:
                shutil.copyfileobj(src, dest)


def fetch(cache, name, offline):
    hashes, repo, asset, suffix, _ = ARCHIVES[name]
    path = cache/name
    if path.exists():
        if digest(path) in hashes:
            return path
        if offline:
            raise ValueError(f"SHA-256 mismatch: {path}. Replace the damaged archive.")
        # Preserve unverified user files for inspection.
        import uuid
        bad = cache/(name+".invalid-"+uuid.uuid4().hex[:8])
        path.rename(bad)
        print(f"SHA-256 mismatch. Saved {bad.name}, retrying.")
    if offline:
        raise FileNotFoundError(f"Missing {path}. See docs/Install.md.")
    work = cache/(name+".parts")
    work.mkdir(exist_ok=True)
    part = cache/(name+".partial")
    urls = [f"https://github.com/{repo}/releases/download/{suffix}",
            f"https://api.github.com/repos/{repo}/releases/assets/{asset}"]
    print("Downloading", name, "(resumable)", flush=True)
    for url in urls:
        try:
            pieces(url, part, SIZES[name], work)
        except OSError as error:
            print(f"{name}: {error}. Retaining completed blocks.", flush=True)
            continue
        if digest(part) in hashes:
            part.replace(path)
            for i in range(0, SIZES[name], BLOCK):
                (work/str(i)).unlink(missing_ok=True)
            return path
        print("SHA-256 mismatch. Retrying all blocks.", flush=True)
        for i in range(0, SIZES[name], BLOCK):
            (work/str(i)).unlink(missing_ok=True)
        part.unlink()
    print("Switching to a single transfer. Re-run Setup.cmd to resume.", flush=True)
    for url in urls:
        try:
            if part.exists() and part.stat().st_size >= SIZES[name]:
                part.unlink()
            request(url, part, resume=part.exists())
        except OSError:
            continue
        if digest(part) in hashes:
            part.replace(path)
            return path
        part.unlink()
    raise RuntimeError(f"Cannot verify {name}. Retry Setup.cmd or see docs/Install.md.")


def make_offline(stage):
    # Rebuild solely from the public ZIP inventory and freshly verified libraries.
    import json
    inventory = ROOT/"sources"/"setup-files.json"
    files = json.loads(inventory.read_text("utf8"))
    name = ROOT.name
    target = ROOT.parent/(name+"-offline.zip")
    if target.exists():
        raise FileExistsError(f"Move the previous offline ZIP before retrying: {target}")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        output = Path(tmp)/target.name
        with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as z:
            for rel, expected in files.items():
                src = (ROOT/rel).resolve(strict=True)
                if not src.is_relative_to(ROOT) or src.relative_to(ROOT).as_posix() != rel:
                    raise ValueError(f"Unexpected package path: {rel}")
                data = src.read_bytes()
                if hashlib.sha256(data).hexdigest() != expected:
                    raise ValueError(f"Changed setup file: {rel}. Extract a fresh setup ZIP.")
                z.writestr(name+"/"+rel, data)
            for path in stage.glob("*.dll"):
                z.write(path, name+"/runtime/engine/"+path.name)
        with zipfile.ZipFile(output) as z:
            if z.testzip():
                raise ValueError("Offline ZIP verification failed")
        output.rename(target)
    print("Offline ZIP ready:", target, "\nSHA-256:", digest(target))


def setup(cache, offline, pack=False):
    cache.mkdir(parents=True, exist_ok=True)
    if not offline:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(fetch, cache, key, False) for key in ARCHIVES]
            for job in jobs:
                job.result()
    with tempfile.TemporaryDirectory(dir=ENGINE) as tmp:
        stage = Path(tmp)
        for name, (*_, libraries) in ARCHIVES.items():
            archive = fetch(cache, name, True)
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
                raise ValueError("Missing library in " + name)
        if pack:
            make_offline(stage)
            return
        for lib in stage.glob("*.dll"):
            lib.replace(ENGINE/lib.name)
    subprocess.run([ROOT/"CutBrio.exe", "doctor"], cwd=ROOT, check=True)
    print("CutBrio is ready. Setup downloads are cached in", cache)



if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, default=ROOT/"build"/"native050")
    p.add_argument("--offline", action="store_true", help="Only use verified files in --cache")
    p.add_argument("--make-offline", action="store_true", help="Create a local, ready-to-use ZIP")
    args = p.parse_args()
    try:
        setup(args.cache.resolve(), args.offline, args.make_offline)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as e:
        sys.exit(f"Setup failed: {e}")
