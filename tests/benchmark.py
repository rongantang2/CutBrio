"""Compare two Windows CutBrio builds over MCP using generated test patterns only."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cutbrio import media

CASES = {"SDR": ("1080x1920", 30, "bt709"), "HLG": ("1080x1920", 60, "arib-std-b67"),
         "PQ": ("2160x3840", 60, "smpte2084")}


def generate(folder, name):
    size, fps, trc = CASES[name]
    hdr = name != "SDR"
    fmt, prim, space = ("yuv420p10le", "bt2020", "bt2020nc") if hdr else ("yuv420p", "bt709", "bt709")
    codec = (["-c:v", "libx265", "-x265-params", "log-level=error:keyint=60:min-keyint=60:scenecut=0",
              "-tag:v", "hvc1"] if hdr else ["-c:v", "libx264", "-g", 30, "-sc_threshold", 0])
    media.ffmpeg(["-f", "lavfi", "-i", f"testsrc2=s={size}:r={fps}:d=7,format={fmt}",
                  "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=7",
                  "-vf", f"setparams=range=tv:color_primaries={prim}:color_trc={trc}:colorspace={space}",
                  "-color_trc", trc, "-colorspace", space, "-color_primaries", prim, "-color_range", "tv",
                  *codec, "-preset", "ultrafast", "-crf", 18, "-c:a", "aac", "-b:a", "160k",
                  folder / (name + ".mp4")])
    tags = media.probe(folder / (name + ".mp4"))["color"]
    if (tags["color_transfer"], tags["color_space"], tags["color_primaries"]) != (trc, space, prim):
        raise ValueError(f"Invalid test input: {name} {tags}")


@contextmanager
def client(exe, folder):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CUTBRIO_")}
    with subprocess.Popen([exe, "mcp"], cwd=folder, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, encoding="utf-8") as child:
        def call(name, **params):
            request = dict(jsonrpc="2.0", id=1, method="tools/call",
                           params=dict(name="cutbrio_" + name, arguments=params))
            t = perf_counter()
            child.stdin.write(json.dumps(request) + "\n")
            child.stdin.flush()
            response = json.loads(child.stdout.readline())["result"]
            if response["isError"]:
                raise RuntimeError(response["content"][0]["text"])
            return json.loads(response["content"][0]["text"]), round((perf_counter()-t)*1000, 3)
        try:
            yield call
        finally:
            child.stdin.close()


def trial(exe, folder, name, edited, run, side):
    prefix = f"{name}-{edited}-{run}-{side}"
    project = str(folder / (prefix + ".cutbrio"))
    times, hashes = {}, {}
    with client(exe, folder) as call:
        call("create", project=project, width=1080, height=1920, fps=30)
        source = str(folder / (name + ".mp4"))
        _, times["import"] = call("edit", project=project, operations=[dict(op="import", path=source, id="m")])
        ops = [dict(op="place", asset="m", id="a", length=195 if edited else 180)]
        if edited:
            ops += [dict(op="trim", id="a", start=15, stop=195, ripple=True),
                    dict(op="split", id="a", at=60, right="b"), dict(op="split", id="b", at=120, right="c"),
                    dict(op="set", id="a", values={"gain": -4}),
                    dict(op="set", id="b", values={"mirror": True}),
                    dict(op="set", id="c", values={"gain": -3, "saturation": 1.04})]
            ops += [dict(op="title", text=f"Test {i+1}", start=i*60, length=60) for i in range(3)]
        _, times["edit"] = call("edit", project=project, operations=ops)
        at = [25, 85, 145][run % 3]
        for label, ext, opts in [
                ("frame", "png", dict(start=at, preview=True)),
                ("repeat_frame", "png", dict(start=at, preview=True)),
                ("preview", "mp4", dict(start=at, length=30, preview=True)),
                ("repeat_preview", "mp4", dict(start=at, length=30, preview=True)),
                ("export", "mp4", {})]:
            dest = folder / f"{prefix}-{label}.{ext}"
            info, times[label] = call("export", project=project, output=str(dest), **opts)
            if ext == "mp4" and (int(info["frames"]) != opts.get("length", 180)
                                 or not media.color.tagged_sdr(info) or not info["audio"]):
                raise ValueError(info)
            with dest.open("rb") as f:
                hashes[label] = hashlib.file_digest(f, "sha256").hexdigest()
            if label.startswith("repeat_") and hashes[label] != hashes[label[7:]]:
                raise ValueError("Cache mismatch: " + label)
        if name == "SDR":
            bulk = str(folder / (prefix + "-bulk.cutbrio"))
            call("create", project=bulk, width=1080, height=1920, fps=30)
            _, times["repeat_import"] = call("edit", project=bulk, operations=[dict(op="import", path=source, id="m")])
            batch = [dict(op="place", asset="m", id=f"v{i}", length=15) for i in range(500)]
            detail, times["append_500"] = call("edit", project=bulk, operations=batch)
            if [(c["start"], c["length"]) for c in detail["results"]] != [(i*15, 15) for i in range(500)]:
                raise ValueError("Append mismatch")
    return times, hashes


def compare(old, new, folder, runs):
    results = {}
    for name, edited in [("SDR", False), ("HLG", False), ("PQ", False), ("HLG", True)]:
        case = name + ("_edit" if edited else "")
        rows = []
        for run in range(runs):
            row = {}
            for side in (["new", "old"] if run % 2 else ["old", "new"]):
                row[side], hashes = trial(old if side == "old" else new, folder, name, edited, run, side)
                if row.setdefault("sha256", hashes) != hashes:
                    raise ValueError((case, run, "Byte mismatch", [k for k in hashes if hashes[k] != row["sha256"][k]]))
            rows.append(row)
        med = {k: [median(row[side][k] for row in rows) for side in ("old", "new")] for k in rows[0]["old"]}
        print(case, med, flush=True)
        results[case] = dict(median_ms=med, samples=rows)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("--runs", type=int, choices=range(1, 10), default=3)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="CutBrio-bench-") as tmp:
        folder = Path(tmp)
        for name in CASES:
            generate(folder, name)
        results = compare(args.old.resolve(), args.new.resolve(), folder, args.runs)
    if args.report:
        with args.report.open("x", encoding="utf-8") as f:
            json.dump(dict(baseline=args.old.parent.name, candidate=args.new.parent.name,
                           cases=CASES, results=results), f, indent=2)


if __name__ == "__main__":
    main()
