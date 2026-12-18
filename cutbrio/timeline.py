"""Frame-indexed project model and public, discoverable editing operations."""
from copy import deepcopy
import inspect
from pathlib import Path
import re

from .media import MEDIA, number, probe, source_info

ACTIONS = {}
CATALOG = {}
ID = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")


def action(codes):
    def register(func):
        name = func.__name__.removesuffix("_")
        ACTIONS[name] = func
        params = list(inspect.signature(func).parameters.values())[2:]
        CATALOG[name] = dict(design=codes, description=func.__doc__,
                             required=[p.name for p in params if p.default is p.empty],
                             defaults={p.name: p.default for p in params if p.default is not p.empty})
        return func
    return register


def apply_batch(state, operations, allocate):
    results = []
    tails = {}
    for index, row in enumerate(operations, 1):
        try:
            if not isinstance(row, dict):
                raise ValueError("每项必须为对象")
            params = row.copy()
            name = params.pop("op")
            append = (name == "place" and params.get("start") is None
                      and params.get("mode", "place") == "place")
            if append:
                track = params.get("track", "V1")
                if track in tails:
                    params["start"] = tails[track]
            else:
                # Any other operation can change the track end or active sequence.
                tails.clear()
            for flag in ("ripple", "recursive", "audio", "reverse"):
                if flag in params and type(params[flag]) is not bool:
                    raise ValueError(f"{flag} 需要布尔值")
            if len(name) == 3 and re.fullmatch("[A-Z][0-9]{2}", name):
                from .numbered import mutate
                result = mutate(name, state, params, allocate)
            elif name not in ACTIONS:
                raise ValueError(f"未知动作 {name}")
            else:
                result = ACTIONS[name](state, allocate, **params)
            if append:
                tails[track] = end(result)
            # place returns a new receipt containing only an id and two integers.
            results.append(result if name == "place" else deepcopy(result))
        except (ValueError, TypeError, KeyError, IndexError, OSError, ArithmeticError, AttributeError) as e:
            raise ValueError(f"操作 {index} 失败，已回滚：{e}") from e
    from .sequence import resolve_bindings
    resolve_bindings(state)
    return results


def end(c):
    return c["start"] + c["length"]


def duration(s):
    return max((end(c) for c in s["clips"].values()), default=0)


def summary(s):
    frames = duration(s)
    return dict(width=s["width"], height=s["height"], fps=s["fps"], frames=frames,
                seconds=frames / s["fps"], assets=len(s["assets"]), clips=len(s["clips"]),
                tracks=[t["id"] for t in s["tracks"]])


def track_by_id(s, key, writable=True):
    for t in s["tracks"]:
        if t["id"] == key:
            if writable and t["locked"]:
                raise ValueError(f"轨道已锁定 {key}")
            return t
    raise ValueError(f"找不到轨道 {key}")


def get(s, key):
    c = s["clips"][key]
    track_by_id(s, c["track"])
    return c


def members(s, track):
    return sorted((c for c in s["clips"].values() if c["track"] == track),
                  key=lambda c: c["start"])


def grouped_clips(s):
    grouped = {}
    for clip in s["clips"].values():
        grouped.setdefault(clip["track"], []).append(clip)
    for items in grouped.values():
        items.sort(key=lambda c: c["start"])
    return grouped


def put(s, allocate, c, id=None):
    key = id or allocate("C")
    if not ID.fullmatch(key) or key in s["clips"]:
        raise ValueError(f"片段编号无效或重复 {key}")
    track_by_id(s, c["track"])
    s["clips"][key] = c
    c["id"] = key
    return {"id": key, "start": c["start"], "length": c["length"]}


def hexc(value):
    if not re.fullmatch("[a-fA-F0-9]{6}", value):
        raise ValueError("颜色使用六位RGB十六进制值")
    return value


def validate(s):
    from .sequence import check_graph
    check_graph(s)
    grouped = grouped_clips(s)
    for t in s["tracks"]:
        previous = None
        for c in grouped.get(t["id"], ()):
            number(c["start"], 0, integer=True)
            number(c["length"], 1, integer=True)
            if c["kind"] != t["kind"]:
                raise ValueError(f'{c["id"]} 与轨道类型不匹配')
            if t["kind"] == "text":
                continue
            if t["kind"] == "video" and previous and end(previous) > c["start"]:
                raise ValueError(f'同轨画面重叠 {previous["id"]} / {c["id"]}，请换轨')
            if "layer" in c:
                previous = c
                continue
            asset = s["assets"][c["asset"]]
            if asset["kind"] != "image" and "mapping" not in c:
                number(c["offset"], -1e-7)
                stop = c["offset"] + c["length"] * c["speed"] / s["fps"]
                if asset["seconds"] and stop > asset["seconds"] + 0.5 / s["fps"] + 1e-7:
                    raise ValueError(f'{c["id"]} 超出源片尾，所需 {stop:.5f}s，可用 {asset["seconds"]}s')
            n = c.get("dissolve", 0)
            if n:
                if not previous or end(previous) != c["start"] or n > previous["length"]:
                    raise ValueError(f'{c["id"]} 叠化需要相邻且足够长的前段')
                if asset["kind"] != "image" and (c["reverse"] or c["offset"] < n*c["speed"]/s["fps"] - 1e-7):
                    raise ValueError(f'{c["id"]} 叠化需要至少 {n} 帧向前余量且须正放')
            previous = c


@action("P06 Q03")
def canvas(s, allocate, width=None, height=None, background=None):
    """调整画布和底色。"""
    for k, v in (("width", width), ("height", height)):
        if v is not None:
            if number(v, 16, 8192, True) % 2:
                raise ValueError("画布宽高必须为偶数")
            s[k] = v
    if background is not None:
        s["background"] = hexc(background)
    return summary(s)


@action("A02")
def import_(s, allocate, path, id=None, recursive=False, input_transfer=None):
    """登记文件或目录。单文件可指定 id 和已确认的 input_transfer（bt709、arib-std-b67、smpte2084）。"""
    p = Path(path).resolve(strict=True)
    if p.is_dir():
        if id or input_transfer is not None:
            raise ValueError("目录不能指定单个素材编号或传递函数")
        paths = p.rglob("*") if recursive else p.iterdir()
        return [import_(s, allocate, f) for f in sorted(paths)
                if f.is_file() and f.suffix.lower() in MEDIA]
    for key, old in s["assets"].items():
        if Path(old["path"]) == p and (not id or key == id):
            if input_transfer and input_transfer != (old.get("color") or {}).get("input_transfer"):
                raise ValueError("修改已有素材的传递函数请用 relink")
            return {"id": key, "reused": True}
    key = id or allocate("M")
    if not ID.fullmatch(key) or key in s["assets"]:
        raise ValueError(f"素材编号无效或重复 {key}")
    asset = source_info(p,input_transfer=input_transfer)
    s["assets"][key] = asset
    return {"id": key, **asset}


@action("A09")
def relink(s, allocate, asset, path, input_transfer=None):
    """重新连接指定素材的本地文件。"""
    info = probe(path,input_transfer=input_transfer)
    old = s["assets"][asset]
    if old["kind"] != info["kind"] or (old["audio"] is not None and info["audio"] is None):
        raise ValueError("新旧媒体流不兼容")
    s["assets"][asset] = info
    return info


@action("A10")
def forget(s, allocate, asset):
    """移除未使用的文件引用。"""
    from .lettering import references
    if (any(c.get("asset")==asset or asset in references(c) for q in [s,*s.get("sequences",{}).values()] for c in q["clips"].values())
        or any(asset in references(entry) for entry in s.get("headlines",{}).values())):
        raise ValueError("素材仍有引用")
    return s["assets"].pop(asset)["path"]


@action("Q13")
def add_track(s, allocate, id, kind):
    """新增 video、audio 或 text 轨道，后添加的视频层在上方。"""
    if kind not in ("video", "audio", "text") or not ID.fullmatch(id):
        raise ValueError("非法轨道类型或编号")
    if any(t["id"] == id for t in s["tracks"]):
        raise ValueError("轨道已存在")
    s["tracks"].append(dict(id=id, kind=kind, locked=False, muted=False, gain=0))
    return id


@action("Q15 Q16 U02 U04")
def track(s, allocate, id, muted=None, locked=None, gain=None, index=None):
    """设静音或隐藏、锁定、轨道增益和顺序。"""
    t = track_by_id(s, id, False)
    for k, value in (("locked", locked), ("muted", muted)):
        if value is not None:
            if type(value) is not bool:
                raise ValueError(f"{k} 需要布尔值")
            t[k] = value
    if gain is not None:
        t["gain"] = number(gain, -96, 24)
    if index is not None:
        number(index, 0, len(s["tracks"])-1, True)
        s["tracks"].remove(t)
        s["tracks"].insert(index, t)
    return t.copy()


@action("Q14")
def remove_track(s, allocate, id):
    """删除空轨。"""
    if members(s, id):
        raise ValueError("轨道非空")
    s["tracks"].remove(track_by_id(s, id))
    return id


@action("Q18 Q19 Q20")
def marker(s, allocate, id, at=None, label=""):
    """写标记，省略 at 时删除。"""
    if not ID.fullmatch(id) or not isinstance(label, str):
        raise ValueError("无效标记编号或文字")
    if at is None:
        return s["markers"].pop(id)
    s["markers"][id] = dict(at=number(at, 0, integer=True), label=label)
    return id


def adjust(c, first, last, fps):
    """Keep source timestamps, animation phase and reverse trims aligned."""
    if last <= first:
        raise ValueError("裁剪结果须至少保留一帧")
    left, right = first - c["start"], end(c) - last
    if c["kind"] != "text":
        c["offset"] += (right if c["reverse"] else left) * c["speed"] / fps
        c["phase"] += left
    elif c.get("vfx"):
        c["phase"] = c.get("phase",0)+left
    if "lettering" in c:
        # A cut must not trigger a second entrance or replay a linked sound.
        art=c["lettering"]
        art.setdefault("duration",c["length"])
        art["phase"]=art.get("phase",0)+left
    c.update(start=first, length=last-first)


@action("C07")
def split(s, allocate, id, at, right=None):
    """在工程帧 at 切分，原编号留左侧，right 指定新编号。"""
    c = get(s, id)
    if not c["start"] < at < end(c):
        raise ValueError("切点必须在片段内部")
    tail = deepcopy(c)
    tail.pop("dissolve", None)
    adjust(tail, at, end(c), s["fps"])
    adjust(c, c["start"], at, s["fps"])
    return put(s, allocate, tail, right)


def shift_from(s, tracks, boundary, delta):
    for key in tracks:
        track_by_id(s, key)
        for c in members(s, key):
            if c["start"] >= boundary:
                c["start"] += delta


@action("C08 C09")
def cut(s, allocate, tracks, start, length, ripple=True):
    """删除指定轨道内的区间。ripple 为真时合拢。"""
    number(start, 0, integer=True)
    stop = start + number(length, 1, integer=True)
    if not isinstance(tracks, list) or not tracks or len(set(tracks)) != len(tracks):
        raise ValueError("tracks 应为无重复编号的非空数组")
    removed = []
    for key in tracks:
        track_by_id(s, key)
        for c in members(s, key):
            if c["start"] >= stop or end(c) <= start:
                continue
            if c["start"] < start and end(c) > stop:
                split(s, allocate, c["id"], stop)
                adjust(c, c["start"], start, s["fps"])
            elif c["start"] < start:
                adjust(c, c["start"], start, s["fps"])
            elif end(c) > stop:
                adjust(c, stop, end(c), s["fps"])
                c.pop("dissolve", None)
            else:
                removed.append(c["id"])
                del s["clips"][c["id"]]
    if ripple:
        shift_from(s, tracks, stop, -length)
    return {"removed": removed, "shift": -length if ripple else 0}


@action("C01 C02 C03 C04")
def place(s, allocate, asset, track="V1", start=None, length=None, source=0, id=None,
          mode="place", audio=True, speed=1, reverse=False):
    """源起点 source 用秒。start 与 length 用帧，省略起点则追加。mode 选 place、insert、overwrite。"""
    info = s["assets"][asset]
    kind = track_by_id(s, track)["kind"]
    if kind == "text" or info[kind] is None:
        raise ValueError(f"素材缺少 {kind} 流")
    if not isinstance(reverse, bool) or not isinstance(audio, bool):
        raise ValueError("audio 和 reverse 需要布尔值")
    number(source, 0)
    number(speed, 0.125, 8)
    if length is None:
        if info["kind"] == "image":
            length = 3 * s["fps"]
        else:
            length = round((info["seconds"]-source)*s["fps"]/speed)
    number(length, 1, integer=True)
    if start is None:
        start = max((end(c) for c in s["clips"].values() if c["track"] == track), default=0)
    number(start, 0, integer=True)
    if mode == "overwrite":
        cut(s, allocate, [track], start, length, False)
    elif mode == "insert":
        for c in members(s, track):
            if c["start"] < start < end(c):
                split(s, allocate, c["id"], start)
        shift_from(s, [track], start, length)
    elif mode != "place":
        raise ValueError("未知放置模式")
    c = dict(kind=kind, asset=asset, track=track, start=start, length=length, offset=source,
             speed=speed, reverse=reverse, enabled=True, audio=audio, phase=0,
             keys={}, props={}, effects=[])
    return put(s, allocate, c, id)


@action("C11")
def move(s, allocate, id, start, track=None):
    """移动到指定帧和可选的目标轨。"""
    c = get(s, id)
    if track:
        track_by_id(s, track)
        c["track"] = track
    c["start"] = number(start, 0, integer=True)
    return {"track": c["track"], "start": start}


@action("C12")
def duplicate(s, allocate, id, start, track, new_id=None):
    """复制片段及效果到指定位置。"""
    c = deepcopy(s["clips"][id])
    c.update(start=start, track=track)
    return put(s, allocate, c, new_id)


@action("C14")
def replace(s, allocate, id, asset, source=0):
    """替换媒体，保持时长和效果。"""
    c = get(s, id)
    if c["kind"] == "text" or s["assets"][asset][c["kind"]] is None:
        raise ValueError("媒体流不匹配")
    c.update(asset=asset, offset=number(source, 0))
    return id


@action("C17 T21")
def remove(s, allocate, id, ripple=False):
    """移除一个实例，可选择合拢本轨。"""
    c = get(s, id)
    del s["clips"][id]
    if ripple:
        shift_from(s, [c["track"]], end(c), -c["length"])
    return id


@action("D01 D02 D03 T04")
def trim(s, allocate, id, start=None, stop=None, ripple=False):
    """设置新的绝对头尾，stop 为不包含的终点。波纹模式固定原起点。"""
    c = get(s, id)
    original, last = c["start"], end(c)
    adjust(c, original if start is None else start, last if stop is None else stop, s["fps"])
    if ripple:
        c["start"] = original
        shift_from(s, [c["track"]], last, end(c)-last)
    return {"start": c["start"], "stop": end(c)}


@action("D04")
def roll(s, allocate, left, right, delta):
    """滚动相邻剪点，delta 是有符号帧数。"""
    a, b = get(s, left), get(s, right)
    if a["track"] != b["track"] or end(a) != b["start"]:
        raise ValueError("要求同轨且相邻的两段")
    point = end(a) + number(delta, integer=True)
    adjust(a, a["start"], point, s["fps"])
    adjust(b, point, end(b), s["fps"])
    return point


@action("D05 U14")
def slip(s, allocate, id, seconds):
    """滑移源范围，偏移单位秒。"""
    c = get(s, id)
    if c["kind"] == "text" or s["assets"][c["asset"]]["kind"] == "image":
        raise ValueError("滑移只支持有时长的媒体")
    c["offset"] += number(seconds)
    return c["offset"]


@action("D06")
def slide(s, allocate, id, delta):
    """滑动中段并调整两侧邻居。"""
    c = get(s, id)
    items = members(s, c["track"])
    i = items.index(c)
    if i == 0 or i == len(items)-1 or end(items[i-1]) != c["start"] or end(c) != items[i+1]["start"]:
        raise ValueError("必须有两个相邻片段")
    a, b = items[i-1], items[i+1]
    c["start"] += number(delta, integer=True)
    adjust(a, a["start"], c["start"], s["fps"])
    adjust(b, end(c), end(b), s["fps"])
    return c["start"]


@action("D07")
def detach(s, allocate, id, track="A1", new_id=None):
    """分离原声，生成可独立编辑的声音片段。"""
    c = get(s, id)
    if c["kind"] != "video" or not c["audio"] or s["assets"][c["asset"]]["audio"] is None:
        raise ValueError("没有可分离的声音")
    voice = deepcopy(c)
    voice.pop("dissolve", None)
    voice.update(kind="audio", track=track)
    c["audio"] = False
    return put(s, allocate, voice, new_id)


@action("S01 S02 S03 S08")
def retime(s, allocate, id, speed=None, length=None, reverse=None, ripple=False):
    """保持源区间，指定倍速或目标帧数，可倒放。"""
    c = get(s, id)
    if c["kind"] == "text" or s["assets"][c["asset"]]["kind"] == "image":
        raise ValueError("变速只支持有时长的媒体，文字或图片时长可用 trim 调整")
    old = end(c)
    span = c["length"] * c["speed"]
    if speed is not None and length is not None:
        raise ValueError("speed 与 length 只给一个")
    if speed is not None:
        number(speed, 0.125, 8)
        length = max(1, round(span/speed))
    if length is not None:
        c["length"] = number(length, 1, integer=True)
        c["speed"] = number(span/length, 0.125, 8)
    if reverse is not None:
        if type(reverse) is not bool:
            raise ValueError("reverse 需要布尔值")
        c["reverse"] = reverse
    if ripple and old != end(c):
        shift_from(s, [c["track"]], old, end(c)-old)
    return {"length": c["length"], "speed": c["speed"], "reverse": c["reverse"]}


@action("E07 E08 E09")
def dissolve(s, allocate, id, frames):
    """给后一视频片段设置前置叠化帧数，0 清除。需要源头余量。"""
    c = get(s, id)
    if c["kind"] != "video":
        raise ValueError("叠化只支持视频轨")
    c["dissolve"] = number(frames, 0, integer=True)
    return frames
