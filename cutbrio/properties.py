"""Typed editing surface shared by the CLI, MCP and renderer."""
from pathlib import Path
from math import floor
import re

from .media import number
from .timeline import action, get, put, hexc, members, end

PROPS = {
    "x": (-32768, 32768), "y": (-32768, 32768), "scale": (0.01, 8),
    "rotation": (-36000, 36000), "opacity": (0, 1), "gain": (-96, 24),
    "pan": (-1, 1), "fade_in": (0, 1000000), "fade_out": (0, 1000000),
    "brightness": (-1, 1), "contrast": (0, 3), "saturation": (0, 3),
    "hue": (-360, 360), "blur": (0, 100), "sharpen": (-1, 1.5),
    "pixelate": (1, 128), "border": (0, 200),
}
BOOLEANS = ("mirror", "flip", "enabled", "audio", "invert", "mono")
CHOICES = {"fit": ["contain", "cover", "stretch", "native"], "mask": ["none", "ellipse"]}
ANIMATED = ("x", "y", "scale", "rotation", "gain", "opacity")
TEXT_PROPS = ("font", "size", "color", "outline", "outline_color", "shadow",
              "align", "margin", "bold", "italic", "box", "x", "y", "fade_in", "fade_out")


def text_style(values):
    for key, v in values.items():
        if key not in TEXT_PROPS:
            raise ValueError(f"未知文字属性 {key}")
        if key in ("color", "outline_color"):
            hexc(v)
        elif key == "font":
            if not re.fullmatch(r"[\w .-]{1,100}", v):
                raise ValueError("无效字体名")
        elif key in ("bold", "italic", "box"):
            if type(v) is not bool:
                raise ValueError(f"{key} 需要布尔值")
        elif key == "align":
            number(v, 1, 9, True)
        else:
            number(v, 1 if key == "size" else 0, 32768, True)


@action("L03 L04 L05 L07 L08 L09 U01 U03 U04 U12 Y01 Y02 F04 F07 F08 C15")
def set_(s, allocate, id, values):
    """写片段属性。scale 以1为原尺寸，x/y 为相对画布中心偏移，淡入淡出用帧。"""
    c = get(s, id)
    if "enabled" in values:
        if type(values["enabled"]) is not bool:
            raise ValueError("enabled 需要布尔值")
        c["enabled"] = values["enabled"]
    if c["kind"] == "text":
        values = {k: v for k, v in values.items() if k != "enabled"}
        text_style(values)
        c["style"].update(values)
        return values
    for k, v in values.items():
        if c["kind"] == "audio" and k not in ("gain", "pan", "mono", "fade_in", "fade_out", "enabled", "audio"):
            raise ValueError(f"声音片段不支持 {k}")
        if k in ("enabled", "audio"):
            if type(v) is not bool:
                raise ValueError("需要布尔值")
            c[k] = v
            continue
        if k in PROPS:
            number(v, *PROPS[k], integer=k in ("fade_in", "fade_out", "pixelate", "border"))
        elif k in BOOLEANS:
            if type(v) is not bool:
                raise ValueError(f"{k} 需要布尔值")
        elif k in CHOICES:
            if v not in CHOICES[k]:
                raise ValueError(f"{k} 支持 {CHOICES[k]}")
        elif k == "crop":
            if not isinstance(v, list) or len(v) != 4:
                raise ValueError("crop 为 [x,y,w,h]")
            for i, n in enumerate(v):
                number(n, 0 if i < 2 else 2, 32768, True)
        elif k == "border_color":
            hexc(v)
        else:
            raise ValueError(f"未知属性 {k}")
        c["props"][k] = v
    return values


@action("L21")
def reset(s, allocate, id, fields):
    """清除指定字段的静态设置与关键帧。"""
    c = get(s, id)
    for k in fields:
        if k == "enabled" or (k == "audio" and c["kind"] != "text"):
            c[k] = True
        c.get("props", {}).pop(k, None)
        c.get("style", {}).pop(k, None)
        c.get("keys", {}).pop(k, None)
    return fields


@action("K04 K07 K08 K09")
def animate(s, allocate, id, field, points, easing="linear"):
    """设置整条曲线。points 为按局部帧升序的 [帧,数值] 数组，空数组清除。"""
    c = get(s, id)
    if field not in ANIMATED or c["kind"] == "text" or easing not in ("linear", "hold", "smooth"):
        raise ValueError(f"支持属性 {ANIMATED} 和 linear/hold/smooth")
    if c["kind"] == "audio" and field != "gain":
        raise ValueError("声音片段仅支持 gain 动画")
    if len(points) > 100:
        raise ValueError("每条曲线最多100个点")
    last = -1
    result = []
    for time, value in points:
        last = number(time, last+1, c["length"], True)
        result.append([time+c["phase"], number(value, *PROPS[field])])
    if result:
        c["keys"][field] = {"points": result, "easing": easing}
    else:
        c["keys"].pop(field, None)
    return result


# Public effect names map to numeric, bounded FFmpeg parameters.
EFFECTS = {
    "highpass": ("audio", "highpass", {"f": (10, 20000, 100)}),
    "lowpass": ("audio", "lowpass", {"f": (10, 20000, 8000)}),
    "equalizer": ("audio", "equalizer", {"f": (10, 20000, 1000), "g": (-24, 24, 0), "w": (0.1, 20, 1)}),
    "compress": ("audio", "acompressor", {"threshold": (0.001, 1, 0.125), "ratio": (1, 20, 3),
                                         "attack": (0.01, 2000, 10), "release": (0.1, 9000, 120)}),
    "limit": ("audio", "alimiter", {"limit": (0.0625, 1, 0.95), "level": (0, 0, 0), "latency": (1, 1, 1)}),
    "gate": ("audio", "agate", {"threshold": (0.001, 1, 0.03)}),
    "denoise": ("audio", "afftdn", {"nr": (0.01, 50, 10)}),
    "pitch": ("audio", "rubberband", {"pitch": (0.5, 2, 1)}),
    "blur": ("video", "gblur", {"sigma": (0.1, 100, 5)}),
    "balance": ("video", "colorbalance", {"rs": (-1,1,0), "gs": (-1,1,0), "bs": (-1,1,0),
                                         "rm": (-1,1,0), "gm": (-1,1,0), "bm": (-1,1,0)}),
    "unsharp": ("video", "unsharp", {"la": (-1.5, 1.5, 0.6)}),
    "vignette": ("video", "vignette", {"angle": (0, 1.5, 0.6)}),
    "noise": ("video", "noise", {"alls": (0, 100, 10), "all_seed": (0, 2147483647, 1)}),
    "key": ("video", "colorkey", {"color": "00FF00", "similarity": (0.01, 1, 0.15), "blend": (0, 1, 0.05)}),
}


def effect_filter(name, values):
    kind, op, defs = EFFECTS[name]
    if values.keys() - defs.keys():
        raise ValueError(f"{name} 允许参数 {list(defs)}")
    settings = []
    for key, spec in defs.items():
        if isinstance(spec, str):
            val = "0x" + hexc(values.get(key, spec))
        else:
            val = number(values.get(key, spec[2]), spec[0], spec[1],
                         integer=key in ("all_seed", "alls", "latency", "level"))
        settings.append(f"{key}={val}")
    return kind, op + "=" + ":".join(settings)


@action("E01 E02 E03 E04 E05 N01 N02 N03 N04 N05 N09 F02 F12 F13 Y05")
def effects(s, allocate, id, chain):
    """按顺序替换效果链，每项含 name、可选 params 与 bypass。空列表清除。"""
    c = get(s, id)
    if not isinstance(chain, list):
        raise ValueError("chain 须为数组")
    if c["kind"] == "text":
        raise ValueError("文字请使用 style")
    for item in chain:
        kind, _ = effect_filter(item["name"], item.get("params", {}))
        if kind == "video" and c["kind"] != "video":
            raise ValueError("声音片段不能添加画面效果")
        if type(item.get("bypass", False)) is not bool:
            raise ValueError("bypass 需要布尔值")
    c["effects"] = chain
    return chain


@action("T02 T11")
def title(s, allocate, text, start, length, track="T1", style=None, id=None):
    """字幕或标题，使用工程帧，align 按数字键盘 1 至 9 对齐。"""
    text_style(style or {})
    if not isinstance(text, str):
        raise ValueError("text 需要字符串")
    return put(s, allocate, dict(kind="text", text=text, start=start, length=length,
                                track=track, style=style or {}, enabled=True), id)


@action("T03")
def text(s, allocate, id, value):
    """只改一条文字。"""
    c = get(s, id)
    if c["kind"] != "text" or not isinstance(value, str):
        raise ValueError("需要文字片段和字符串")
    c["text"] = value
    return id


def srt_frame(token, fps):
    h, m, sec, ms = map(int, re.fullmatch(r"(\d+):(\d{2}):(\d{2})[,.](\d{3})", token).groups())
    return round((h*3600+m*60+sec+ms/1000)*fps)


@action("T08")
def subtitles(s, allocate, path, track="T1", offset=0, style=None):
    """导入 UTF-8 SRT，offset 是有符号帧偏移。"""
    data = Path(path).read_text(encoding="utf-8-sig").strip()
    ids = []
    for block in re.split(r"\n[ \t]*\n", data):
        lines = block.splitlines()
        if lines and lines[0].strip().isdigit():
            lines.pop(0)
        if len(lines) < 2 or "-->" not in lines[0]:
            raise ValueError(f"SRT格式有误，段号 {len(ids)+1}")
        try:
            a, b = [srt_frame(t.strip(), s["fps"]) for t in lines[0].split("-->")]
        except (ValueError, AttributeError):
            raise ValueError(f"SRT时间码有误，段号 {len(ids)+1}") from None
        ids.append(title(s, allocate, "\n".join(lines[1:]), a+offset, max(1, b-a), track, style)["id"])
    return ids


def timecode(t, ass=False):
    units = 100 if ass else 1000
    # Avoid a one-frame late start when ASS rounds 2/30 up to 0.07s.
    n, frac = divmod(floor(t*units+1e-8) if ass else round(t*units), units)
    hours, n = divmod(n, 3600)
    mins, secs = divmod(n, 60)
    if ass:
        return f"{hours}:{mins:02}:{secs:02}.{frac:02}"
    return f"{hours:02}:{mins:02}:{secs:02},{frac:03}"


def srt_data(s):
    items = sorted((c for t in s["tracks"] if not t["muted"] and t["kind"] == "text"
                    for c in members(s, t["id"]) if c["enabled"]), key=lambda c: c["start"])
    return "\n\n".join(f"{i}\n{timecode(c['start']/s['fps'])} --> {timecode(end(c)/s['fps'])}\n{c['text']}"
                       for i, c in enumerate(items, 1)) + "\n"
