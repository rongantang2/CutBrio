"""Make public release assets from a clean checkout, not an installed tree."""
from pathlib import Path
import hashlib, json, subprocess, sys, tempfile, zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cutbrio import VERSION
from scripts.build_engine import SRC_SHA


def run(*args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, check=True)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def factory_pack(directory):
    # Accept only the exact approved audio frames, never copy the source tree or tags.
    manifest = json.loads((ROOT/"scripts/factory.json").read_text("utf8"))
    if len(manifest)!=12:
        raise ValueError("Review factory manifest")
    for name, expected in manifest.items():
        if Path(name).name!=name or not name.endswith(".mp3"):
            raise ValueError("Invalid sound name")
        file = directory/name
        data = file.read_bytes()
        if data.startswith(b"ID3"):
            data = data[50:]
        if hashlib.sha256(data).hexdigest()!=expected:
            raise ValueError("Unexpected MP3 data: "+name)
        yield name,data


def main(out, sounds=None):
    if out.is_relative_to(ROOT):
        raise ValueError("Choose an empty directory outside the source tree")
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Output directory must be empty")
    if subprocess.check_output(["git","status","--porcelain"],cwd=ROOT):
        raise RuntimeError("Commit the reviewed source first")
    python = [sys.executable,"-I","-B","-X","utf8"]
    run(*python,"scripts/check_repo.py")
    src = ROOT/"build/native050/ffsrc.tar.xz"
    if sha(src)!=SRC_SHA:
        raise ValueError("Incorrect scheduler source")
    stem = f"CutBrio-{VERSION}"
    win = stem+"-windows-x64"
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        tmp = Path(temp)
        source = tmp/(stem+"-source.zip")
        setup = tmp/(win+"-setup.zip")
        run("git","archive","--format=zip","--prefix="+stem+"/","-o",source,"HEAD")
        with zipfile.ZipFile(source) as z:
            z.extractall(tmp)
        clean = tmp/stem
        run(*python,"scripts/build.py","--no-zip","--engine-dir",ROOT/"runtime/engine","--out",tmp,cwd=clean)
        folder = tmp/win
        omitted = set()
        with zipfile.ZipFile(setup,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
            for path in sorted(folder.rglob("*")):
                if not path.is_file():
                    continue
                relative = path.relative_to(folder).as_posix()
                if relative.startswith("runtime/engine/") and path.suffix==".dll" and not path.name.startswith("CutBrio"):
                    omitted.add(path.name)
                    continue
                if path.suffix.lower() in {".wav",".mp3",".mov",".mp4",".aicut",".cutbrio",".pyc",".env"} or relative.startswith(("build/","resources/")):
                    raise RuntimeError("Unexpected private asset "+relative)
                z.write(path,win+"/"+relative)
            z.write(src,win+"/sources/ffsrc.tar.xz",compress_type=zipfile.ZIP_STORED)
            if sounds is not None:
                for name, data in factory_pack(sounds):
                    z.writestr(win+"/resources/sounds/factory/"+name, data)
        with zipfile.ZipFile(setup, "a", compression=zipfile.ZIP_DEFLATED) as z:
            inventory = {name[len(win)+1:]: hashlib.sha256(z.read(name)).hexdigest()
                         for name in z.namelist()}
            z.writestr(win+"/sources/setup-files.json", json.dumps(inventory, ensure_ascii=False))
        if len(omitted)!=7:
            raise RuntimeError(f"Check shared library inventory: {omitted}")
        with zipfile.ZipFile(setup) as z:
            if z.testzip():
                raise ValueError("Corrupt archive")
            check = tmp/"install"
            z.extractall(check)
        app = check/win
        run(app/"runtime/python/python.exe","-I","-B","-X","utf8","scripts/setup_media.py",
            "--offline","--cache",ROOT/"build/native050",cwd=app)
        exe = app/"CutBrio.exe"
        if sounds is not None:
            for index,(name,_) in enumerate(factory_pack(app/"resources/sounds/factory")):
                run(exe,"sound_preview",f"preview{index}.wav","--sound","builtin:"+name,cwd=app)
        for args in (["demo","Trial"], ["edit","Trial/Demo.cutbrio","@examples/edits.json","--expected","2","--request","change-01"],
                     ["review","Trial/Demo.cutbrio","Trial/cut.png","[42,46,49,50,51,75]"],
                     ["export","Trial/Demo.cutbrio","Trial/edited.mp4"], ["verify","Trial/edited.mp4"]):
            run(exe,*args,cwd=app)
        manifest = tmp/"SHA256SUMS.txt"
        manifest.write_text("".join(f"{sha(p)}  {p.name}\n" for p in (setup,source)),encoding="ascii",newline="\n")
        for file in (setup,source,manifest):
            file.rename(out/file.name)
        print("Verified assets:",out)


if __name__ == "__main__":
    if len(sys.argv) not in (2,3):
        sys.exit("Usage: python scripts/public_release.py OUTPUT_DIRECTORY [MP3_DIRECTORY]")
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve() if len(sys.argv)==3 else None)
