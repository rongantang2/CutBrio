"""Bounded, process-local preview reuse and conservative decoding choices."""
from collections import OrderedDict
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
from threading import Lock

from . import color


def decode_threads(count):
    return max(2, min(6, (os.cpu_count() or 4) // max(2, count)))


def fills_canvas(s, clip, asset, origin, frames):
    """Only discard the background when an opaque clip covers it for the entire window."""
    if (asset["kind"] != "video" or clip["start"] != origin or clip["length"] < frames
            or clip["reverse"] or clip["speed"] != 1 or clip.get("dissolve")
            or clip["effects"] or clip["keys"]
            or set(clip["props"]) - {"fit", "gain", "mono", "pan", "mirror", "flip",
                                     "brightness", "contrast", "saturation", "hue"}):
        return False
    if color.info(asset)["pix_fmt"] not in {"yuv420p", "yuv420p10le", "yuv422p", "yuv444p"}:
        return False
    w, h = color.dimensions(asset)
    fit = clip["props"].get("fit", "contain")
    if fit == "native":
        return (w, h) == (s["width"], s["height"])
    return fit in ("stretch", "cover") or w * s["height"] == h * s["width"]


def base_length(s, pictures, origin, stop):
    """Number of consecutive opaque cuts that can replace the background."""
    cursor = origin
    for i, (clip, asset) in enumerate(pictures, 1):
        length = min(stop - cursor, clip["length"])
        if clip["track"] != pictures[0][0]["track"] or not fills_canvas(s, clip, asset, cursor, length):
            break
        cursor += length
        if cursor == stop:
            return i
    return 0


def use_nvdec(asset, clip, fps):
    if (os.name != "nt" or color._cpu_only.get() or os.getenv("CUTBRIO_DECODE", "").lower() != "nvdec"
            or asset["video_codec"] != "hevc" or clip["_limit"] < 4 * fps
            or clip["reverse"] or clip["speed"] != 1 or asset["width"] * asset["height"] < 8_000_000):
        return False
    info = color.info(asset)
    return (info["pix_fmt"] == "yuv420p10le" and not info["rotation"]
            and (Path(os.environ["WINDIR"]) / "System32" / "nvcuda.dll").is_file())


def preview_key(args, folder, suffix):
    if os.getenv("CUTBRIO_PREVIEW_CACHE") == "0":
        return None
    from .native import CORE, RENDER
    graph = (folder / "timeline.txt").read_bytes()
    files = [CORE, RENDER]
    files.extend(Path(args[i+1]) for i, arg in enumerate(args) if arg == "-i")
    if b".cube" in graph:
        files.extend((Path(__file__).parent / "tables").glob("*.cube"))
    identities = []
    for path in files:
        st = path.stat()
        identities.append((str(path), st.st_ino, st.st_size, st.st_mtime_ns))
    titles = folder / "titles.ass"
    h = sha256(repr((suffix, args, identities)).encode())
    h.update(sha256(graph).digest())
    if titles.exists():
        h.update(titles.read_bytes())
    return h.digest()


class PreviewCache:
    def __init__(self, budget=32 * 1024**2):
        self.budget = budget
        self.used = 0
        self.entries = OrderedDict()
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            if key in self.entries:
                self.entries.move_to_end(key)
                payload, info = self.entries[key]
                return payload, deepcopy(info)

    def put(self, key, path, info):
        if key is None or path.stat().st_size > self.budget:
            return
        data = path.read_bytes()
        with self.lock:
            if key in self.entries:
                self.used -= len(self.entries.pop(key)[0])
            self.entries[key] = (data, deepcopy(info))
            self.used += len(data)
            while self.used > self.budget or len(self.entries) > 64:
                self.used -= len(self.entries.popitem(last=False)[1][0])


previews = PreviewCache()


def composite_key(s,start,stop,preview,suffix,bitrate):
    """Cache only previews and stills. Include all referenced media, LUTs and decode policy."""
    if os.getenv("CUTBRIO_PREVIEW_CACHE")=="0" or not (suffix==".png" or preview and suffix==".mp4"):
        return None
    import json
    from .media import check_asset
    from .store import lut_paths
    from .native import LIB
    deps=[LIB/"CutBrioFX.dll"]
    for a in s["assets"].values():
        media=color.preview_asset(a) if preview else a
        check_asset(media)
        deps.append(Path(media["path"]))
    deps.extend(Path(item["path"]) for item in lut_paths(s))
    fonts=Path(os.environ["WINDIR"])/"Fonts"
    for q in [s,*s.get("sequences",{}).values()]:
        for c in q["clips"].values():
            if "lettering" in c:
                from .lettering import font_path
                opts=c["lettering"]["style"]
                deps.append(font_path(opts.get("font","msyhbd.ttc" if opts.get("bold",True) else "msyh.ttc")))
            elif "text" in c:
                style=c.get("style",{})
                face=style.get("font","Microsoft YaHei")
                if face in ("Microsoft YaHei","微软雅黑"):
                    deps.append(fonts/("msyhbd.ttc" if style.get("bold") else "msyh.ttc"))
                else:return None
    stamps=[]
    for path in deps:
        if not path.exists():return None
        meta=path.stat()
        stamps.append((str(path),meta.st_ino,meta.st_size,meta.st_mtime_ns))
    payload=[s,start,stop,preview,suffix,bitrate,stamps,os.getenv("CUTBRIO_COLOR"),color._cpu_only.get()]
    return sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()).digest()
