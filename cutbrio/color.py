"""Source colour interpretation and shared, on-demand SDR conversion."""
from contextvars import ContextVar
from functools import lru_cache, wraps
from pathlib import Path
import os
import re

TAGS = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
ENCODE = ("format=rgba,scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,"
          "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709")
PNG = "format=rgba,setparams=range=pc:colorspace=gbr:color_primaries=bt709:color_trc=iec61966-2-1"
DEVICE = ["-init_hw_device", "vulkan=vk:0", "-filter_hw_device", "vk"]
PLACEBO = ("libplacebo=format=yuv444p10le:colorspace=bt709:color_primaries=bt709:"
           "color_trc=bt709:range=tv:peak_detect=false:tonemapping=bt.2446a")
HDR = {"arib-std-b67": "HLG", "smpte2084": "PQ"}
FIELDS = ("color_space", "color_primaries", "color_transfer", "color_range")
TARGET = ("bt709", "bt709", "bt709", "tv")
PROFILE = "BT.2446A-33-v1"
_cpu_only = ContextVar("cpu_only", default=False)


class GPUError(ValueError):
    """A hardware filter failed during execution."""


def retry_on_cpu(operation):
    """Retry a single atomic output after its partial file/decoder has closed."""
    @wraps(operation)
    def guarded(*args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except GPUError:
            if _cpu_only.get():
                raise
            token = _cpu_only.set(True)
            try:
                result = operation(*args, **kwargs)
                if isinstance(result, dict):
                    result["color_fallback"] = "cpu"
                return result
            finally:
                _cpu_only.reset(token)
    return guarded


def describe(stream, input_transfer=None):
    """Keep reported values separate from assumptions. No frame scan or GPU init on import."""
    pix = stream.get("pix_fmt", "")
    sides = stream.get("side_data_list", [])
    rotation = next((s["rotation"] for s in sides if "rotation" in s), 0)
    dv = next((s for s in sides if "dv_profile" in s), {})
    rgb = pix.startswith(("rgb", "bgr", "gbr", "argb", "abgr", "0rgb", "0bgr", "pal"))
    raw = {k: stream.get(k) for k in FIELDS}
    known = {k: v for k, v in raw.items() if v not in (None, "unknown", "unspecified", "reserved")}
    if input_transfer is not None:
        if dv or input_transfer not in ("bt709","arib-std-b67","smpte2084"):
            raise ValueError("仅普通视频可手动指定 bt709、arib-std-b67 或 smpte2084")
        known["color_transfer"] = input_transfer
    transfer = known.get("color_transfer")
    hdr = HDR.get(transfer)
    side_types = [s.get("side_data_type", "") for s in sides]
    issue = None
    if dv:
        compat = dv.get("dv_bl_signal_compatibility_id")
        if (dv["dv_profile"] != 8 or not dv.get("bl_present_flag") or
                {1: "PQ", 4: "HLG"}.get(compat, "unsupported") != hdr or
                known.get("color_space") != "bt2020nc" or known.get("color_primaries") != "bt2020"):
            issue = "无法确认杜比视界兼容基层，请提供已转换的 SDR 源"
    if not transfer and any("mastering display" in v.lower() or "content light" in v.lower()
                            or "hdr" in v.lower() for v in side_types):
        issue = "检测到 HDR 信息但缺少 PQ/HLG 传递函数"
    if not transfer and (known.get("color_space") in ("bt2020nc","bt2020c")
                         or known.get("color_primaries") == "bt2020"):
        issue = "BT.2020 素材缺少传递函数，请确认来源后指定 input_transfer"
    sd = not rotation and stream.get("width", 0) <= 720 and stream.get("height", 0) <= 576
    ntsc = sd and stream.get("height", 0) <= 480
    default = "smpte170m" if ntsc else "bt470bg" if sd else "bt709"
    if rgb:
        matrix, primaries = "gbr", "bt709"
    elif hdr or known.get("color_primaries") == "bt2020" or known.get("color_space") == "bt2020nc":
        matrix, primaries = "bt2020nc", "bt2020"
    else:
        hint = known.get("color_space") or known.get("color_primaries")
        matrix = primaries = hint if hint in ("bt709", "smpte170m", "bt470bg") else default
    defaults = (matrix, primaries, "smpte170m" if matrix == "smpte170m" else "bt709",
                "pc" if rgb or pix.startswith("yuvj") else "tv")
    effective = {k: known.get(k, v) for k, v in zip(FIELDS, defaults)}
    match = re.search(r"(?:p|gray|p0)(9|10|12|14|16)(?:le|be)$", pix)
    depth = str(stream.get("bits_per_raw_sample", ""))
    bits = (int(depth) if depth.isdigit() else 0) or (int(match[1]) if match else
           16 if pix.startswith(("rgb48", "rgba64", "bgr48", "bgra64")) else 8 if pix else None)
    return dict(**raw, pix_fmt=pix, bit_depth=bits, rotation=rotation, input_transfer=input_transfer,
                dynamic_range="unknown" if issue else hdr or "SDR",
                effective=effective, assumed=[k for k in FIELDS if k not in known], side_data=side_types,
                dolby_vision=dv or None, issue=issue)


@lru_cache(maxsize=128)
def _legacy(path, size, modified, index):
    from .media import probe
    return probe(path, video_index=index)["color"]


def info(asset):
    return asset.get("color") or _legacy(asset["path"], asset["size"], asset["modified"], asset["video"])


def dimensions(asset):
    w, h = asset["width"], asset["height"]
    return (h, w) if info(asset)["rotation"] % 180 == 90 else (w, h)


def _table(transfer, hardware):
    # Escape the AVOption and filtergraph levels separately, including drive letters.
    path = (Path(__file__).resolve().parent/"tables"/(HDR[transfer]+".cube")).as_posix()
    path = path.replace(":", r"\:").replace("'", r"\'")
    path = "'" + path.replace("'", r"'\''") + "'"
    if hardware:
        return (f"libplacebo=lut={path}:lut_type=conversion:format=gbrp16le:"
                "apply_dolbyvision=false:apply_filmgrain=false:peak_detect=false:dithering=none")
    return f"lut3d=file={path}:interp=tetrahedral"


@lru_cache(maxsize=4)
def _vulkan(executable):
    from .media import ffmpeg
    from .native import core
    try:
        if not core().ac_filter(b"libplacebo"):
            return False
        # Some drivers initialize successfully but cannot render this LUT format.
        def sample(hw):
            return ffmpeg([*(DEVICE if hw else []), "-f", "lavfi", "-i",
                           "testsrc=s=64x32,format=gbrp16le,setparams=range=pc:color_primaries=bt709:"
                           "color_trc=bt709:colorspace=gbr", "-vf", _table("arib-std-b67",hw),
                           "-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"],binary=True)
        cpu, gpu = sample(False), sample(True)
        return len(cpu) == len(gpu) == 64*32*3 and all(abs(a-b)<=2 for a,b in zip(cpu,gpu))
    except ValueError:
        return False


def gpu():
    from .native import CORE
    return (not _cpu_only.get() and os.getenv("CUTBRIO_COLOR", "cpu").lower() in ("auto", "dynamic")
            and _vulkan(CORE))


def device_args(filters):
    return DEVICE if any("libplacebo=" in f for f in filters) else []


def resize(side):
    from .media import number
    side = number(side, 16, 8192, True)
    return [f"scale='min(iw,{side})':'min(ih,{side})':force_original_aspect_ratio=decrease:force_divisible_by=2"]


def filters(asset):
    """Convert once, after temporal selection and before 8-bit effects/compositing."""
    c = info(asset)
    if c["issue"]:
        raise ValueError(c["issue"] + " " + str(asset["path"]))
    m, p, t, r = (c["effective"][k] for k in FIELDS)
    if m not in {"bt709", "bt2020nc", "smpte170m", "bt470bg", "gbr", "rgb", "smpte240m", "fcc"} or (
        p not in {"bt709", "bt2020", "smpte170m", "bt470bg", "smpte432", "smpte431", "smpte240m", "bt470m"}
        or t not in {"bt709", "smpte170m", "bt2020-10", "bt2020-12", "iec61966-2-1", "linear",
                     "arib-std-b67", "smpte2084", "bt470bg", "smpte240m", "gamma22", "gamma28"}
        or r not in {"tv", "pc"}):
        raise ValueError(f"不支持的输入色彩参数 {m}/{p}/{t}/{r}")
    if m in ("gbr", "rgb"):
        if p == "bt709" and t in ("bt709", "iec61966-2-1"):
            return []
        m = "gbr"
    if (m, p, t, r) == TARGET:
        return ["setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"]
    alpha = c["pix_fmt"].startswith(("yuva", "gbrap", "rgba", "bgra", "argb", "abgr"))
    hardware = t in HDR and not alpha and gpu()
    if (hardware and os.getenv("CUTBRIO_COLOR","auto").lower()=="dynamic"
            and (c["dolby_vision"] or {}).get("rpu_present_flag")):
        result = [f"setparams=colorspace={m}:color_primaries={p}:color_trc={t}:range={r}",
                  PLACEBO + ":apply_dolbyvision=true"]
    else:
        trc = {"gamma22": "bt470m", "gamma28": "bt470bg"}.get(t, t)
        start = (f"zscale=matrixin={m}:primariesin={p}:transferin={trc}:"
                 f"rangein={'full' if r == 'pc' else 'limited'}:")
        result = []
        if t in HDR:
            # The table owns the entire nonlinear BT.2020 RGB -> BT.709 transform.
            # Remove stream-specific display hints so neither backend maps it twice.
            result = [start + f"matrix=gbr:primaries=bt2020:transfer={t}:range=full",
                      "format=gbrap16le" if alpha else "format=gbrp16le", "sidedata=mode=delete",
                      "setparams=colorspace=gbr:color_primaries=bt709:color_trc=bt709:range=pc",
                      _table(t,hardware)]
            start = "zscale=matrixin=gbr:primariesin=bt709:transferin=bt709:rangein=full:"
        result += [start + "matrix=bt709:primaries=bt709:transfer=bt709:range=limited:dither=ordered",
                   "format=yuva444p10le" if alpha else "format=yuv444p10le"]
    return result + ["sidedata=mode=delete"]


def report(asset):
    c = info(asset)
    if c["issue"]:
        return {"issue": c["issue"]}
    chain = filters(asset)
    engine = "libplacebo" if device_args(chain) else "zscale" if any("zscale=" in f for f in chain) else "SDR"
    dynamic = any("apply_dolbyvision=true" in f for f in chain)
    return dict(input=c["dynamic_range"], engine=engine, assumed=c["assumed"], override=c.get("input_transfer"),
                backend="GPU" if engine=="libplacebo" else "CPU",
                profile="dynamic" if dynamic else PROFILE if c["dynamic_range"] in HDR.values() else "SDR",
                dolby_vision=("RPU enabled" if dynamic else
                              "compatible base only") if c["dolby_vision"] else None)


def proxy_profile(asset):
    route = report(asset)
    if "issue" in route:
        raise ValueError(route["issue"])
    return f"CutBrio/{route['profile']}/{route['input']}"


def preview_asset(asset):
    proxy = asset.get("proxy")
    if not proxy or asset.get("video") is None:
        return asset
    if info(asset)["dynamic_range"] != "SDR":
        if proxy.get("proxy_profile") != proxy_profile(asset) or not tagged_sdr(proxy):
            return asset
    return proxy


def tagged_sdr(asset):
    c = info(asset)
    return (tuple(c[k] for k in FIELDS) == TARGET and not c["dolby_vision"]
            and not any(any(word in name.lower() for word in ("ambient viewing", "mastering display",
                        "content light", "hdr", "dolby vision")) for name in c["side_data"]))
