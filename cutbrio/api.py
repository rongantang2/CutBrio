"""Public API for both command-line and model clients."""
from pathlib import Path
import inspect

from .presets import presets
from .lettering import templates
from .cues import sounds, sound_preview, sound_settings, sound_add
from . import VERSION, store, color, native
from .media import check_asset, ffmpeg, probe, read_source
from .properties import PROPS, CHOICES, TEXT_PROPS, BOOLEANS, EFFECTS, ANIMATED
from .render import contact_sheet, render
from .timeline import CATALOG, end, summary, validate
from .numbered import call, catalog, WRITES


def doctor():
    """Report the embedded media library and verify both native entry points."""
    native.check_install()
    from .fields import kernels
    kernels()
    core = native.core()
    with native.Session(["-nostdin"]):
        pass
    return {"cutbrio": VERSION, "backend": "in-process", "ffmpeg": core.ac_version().decode(),
            "ffprobe": "libavformat", "engine": native.CORE.name}


def tools(op=None):
    """List available edit operations or inspect one by its op name."""
    entries = {**CATALOG, "undo": {"required": [], "description": "单独调用，撤销上一批编辑。"},
               "redo": {"required": [], "description": "单独调用，重做上次撤销的编辑。"},
               "restore": {"required": ["revision"], "description": "单独调用，恢复指定版本。"}}
    if op is None:
        return {k: v.get("description", k) for k, v in entries.items()}
    item = entries[op].copy()
    item["op"] = op
    if op == "set":
        item.update(numeric=PROPS, booleans=BOOLEANS, choices=CHOICES, text=TEXT_PROPS,
                    extra=["crop [x,y,width,height]", "border_color RRGGBB"])
    if op == "effects":
        item["effects"] = EFFECTS
    if op == "animate":
        item["fields"] = ANIMATED
    if op == "title":
        item["style"] = TEXT_PROPS
    return item


def create(project, width=1920, height=1080, fps=30):
    """Create a local .cutbrio project. Dimensions are even, fps is integer."""
    return store.create(project, width, height, fps)


def edit(project, operations, expected=None, request=None, dry_run=False, label="编辑"):
    """Apply one atomic list of {op, ...} edits. Use cutbrio_tools(op) for each signature.
    Example: [{"op":"import","id":"m","path":"D:/in.mp4"},{"op":"place","asset":"m","id":"a","length":30}]
    Tracks V1,V2 (video), A1,A2 (audio), T1 (text). Use expected for revision checks and request for retries."""
    return store.edit(project, operations, expected, request, dry_run, label)


def inspect_project(project, revision=None, section="all", start=0, length=None, track=None, id=None):
    """Read all, summary, tracks, assets, clips, markers or history. Times in project frames."""
    if section == "history":
        return store.history(project)
    rev, s = store.read(project, revision)
    clips = {key: c for key, c in s["clips"].items()
             if (not track or track == c["track"]) and end(c) > start
             and (length is None or c["start"] < start+length)}
    if id is not None:
        result = clips.get(id) or s["assets"].get(id) or s["markers"].get(id)
        if not result:
            raise KeyError(id)
    elif section == "summary":
        result = summary(s)
    elif section == "all":
        result = {**s, "clips": clips}
    elif section in ("tracks", "assets", "markers", "clips"):
        result = clips if section == "clips" else s[section]
    else:
        raise ValueError(f"未知查询 {section}")
    return {"revision": rev, "data": result}


def diff(project, before, after):
    """Compare two immutable revisions."""
    return store.difference(store.read(project, before)[1], store.read(project, after)[1])


def export(project, output, start=0, length=None, preview=False, revision=None, crf=18):
    """Render MP4, a PNG frame, WAV mix or full SRT to a new file. Frame units, end exclusive."""
    rev, s = store.read(project, revision)
    return {"revision": rev, **render(s, output, start, length, preview, crf)}


def review(project, output, frames, columns=3, width=320, revision=None):
    """Return a PNG grid of 1-36 ascending timeline frames, left to right, then top to bottom."""
    rev, s = store.read(project, revision)
    return {"revision": rev, **contact_sheet(s, output, frames, columns, width)}


def verify(path):
    """Probe an exported video and decode all video/audio packets."""
    info = probe(path)
    ffmpeg(["-protocol_whitelist", "file", "-i", info["path"], "-map", "0:v?", "-map", "0:a?",
            "-f", "null", "-"])
    return dict(decoded=True, tagged_sdr709=color.tagged_sdr(info) if info["video"] is not None else None, **info)


def preflight(project, revision=None):
    """Check model constraints, offline sources and dependencies before export."""
    rev, s = store.read(project, revision)
    validate(s)
    for asset in s["assets"].values():
        check_asset(asset)
    routes = {k:color.report(a) for k,a in s["assets"].items() if a["video"] is not None}
    return dict(revision=rev, color_routes=routes, **summary(s), **doctor())


def demo(directory):
    """Generate local test media and an editable project, then export it."""
    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=True)
    project = str(root/"Demo.cutbrio")
    for name in ("Demo.cutbrio", "source.mp4", "Demo.mp4", "frame.png"):
        if (root/name).exists():
            raise FileExistsError(root/name)
    source = str(root/"source.mp4")
    ffmpeg(["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=6",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=6",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", source])
    create(project, 640, 360, 25)
    ops = [
        dict(op="import", path=source, id="bars"),
        dict(op="place", asset="bars", id="first", length=50),
        dict(op="place", asset="bars", id="second", length=50, source=3),
        dict(op="dissolve", id="second", frames=8),
        dict(op="set", id="second", values={"mirror": True, "saturation": 0.1}),
        dict(op="detach", id="first", new_id="voice"),
        dict(op="set", id="voice", values={"fade_in": 8, "gain": -4}),
        dict(op="place", asset="bars", id="overlay", track="V2", source=1, start=12,
             length=75, audio=False),
        dict(op="set", id="overlay", values={"scale": 0.32, "y": -65, "border": 3}),
        dict(op="animate", id="overlay", field="x", points=[[0, -155], [74, 155]], easing="smooth"),
        dict(op="title", text="CutBrio  /  多轨合成测试", start=0, length=100,
             style={"size": 28, "margin": 18, "box": True}),
    ]
    edit(project, ops, expected=1, label="可编辑示例")
    export(project, str(root/"frame.png"), start=47)
    video = export(project, str(root/"Demo.mp4"))
    return {"project": project, "output": video, "decoded": verify(video["path"])["decoded"]}


COMMANDS = {"templates":templates, "sounds":sounds, "sound_settings":sound_settings, "sound_add":sound_add,
            "sound_preview":sound_preview, "presets": presets, "doctor": doctor, "tools": tools, "create": create, "edit": edit, "inspect": inspect_project,
            "diff": diff, "export": export, "verify": verify, "probe": probe, "source": read_source,
            "review": review, "preflight": preflight, "demo": demo, "call": call, "catalog": catalog}


def schema(name, func):
    types = {"start": "integer", "length": "integer", "width": "integer", "height": "integer",
             "max_side": "integer", "video_index": "integer",
             "expected": "integer", "fps": "integer", "crf": "integer", "seconds": "number",
             "revision": "integer", "before": "integer", "after": "integer",
             "reset":"boolean", "dry_run": "boolean", "preview": "boolean", "operations": "array",
             "frames": "array", "columns": "integer", "params": "object"}
    required, properties = [], {}
    for key, p in inspect.signature(func).parameters.items():
        item = {"type": types.get(key, "string")}
        if name == "source" and key == "start":
            item["type"] = "number"
        if key == "frames":
            item.update(items={"type": "integer", "minimum": 0}, minItems=1, maxItems=36)
        if key == "operations":
            item["items"] = {"type": "object", "required": ["op"],
                             "properties": {"op": {"type": "string", "enum": list(tools())+sorted(WRITES)}}}
        if p.default is p.empty:
            required.append(key)
        elif p.default is not None:
            item["default"] = p.default
        properties[key] = item
    return {"name": "cutbrio_" + name, "description": func.__doc__ or name,
            "inputSchema": {"type": "object", "properties": properties,
                            "required": required, "additionalProperties": False}}
