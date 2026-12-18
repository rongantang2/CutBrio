"""Media I/O. Never invoke a shell or pass user-supplied filter strings."""
import hashlib
import math
import os
from pathlib import Path
import uuid
from contextlib import contextmanager
from copy import deepcopy
from functools import lru_cache
from . import color, native

ROOT = Path(__file__).resolve().parents[1]
cancelled = None
STILLS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
MEDIA = STILLS | {".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v", ".ts",
                  ".mp3", ".ogg", ".flac", ".m4a", ".aac", ".wav", ".opus"}


def run(name, args, cwd=None, binary=False):
    if name != "ffmpeg":
        raise ValueError("不支持的媒体操作")
    try:
        out, log = native.render(args, cwd, cancelled)
    except ValueError as exc:
        if "-filter_hw_device" in args or "-hwaccel" in args:
            raise color.GPUError(str(exc)) from exc
        raise
    return out if binary else log


def ffmpeg(args, cwd=None, binary=False):
    return run("ffmpeg", ["-nostdin", "-hide_banner", "-loglevel", "error", "-xerror", "-n",
                           *args], cwd, binary)


def number(value, low=None, high=None, integer=False):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"需要有限数值，收到 {value!r}")
    if integer and type(value) is not int:
        raise ValueError(f"需要整数，收到 {value}")
    if (low is not None and value < low) or (high is not None and value > high):
        raise ValueError(f"数值 {value} 超出范围 [{low}, {high}]")
    return value


def probe(file, video_index=None, input_transfer=None):
    """Inspect stream headers. Override transfer only for a known source (bt709, arib-std-b67, smpte2084)."""
    if video_index is not None:
        number(video_index,0,integer=True)
    path = Path(file).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("需要本地媒体文件")
    data = native.describe(path)
    streams = data.get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"
                  and (video_index is None or s["index"] == video_index)
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    if video is None and (video_index is not None or input_transfer is not None):
        raise ValueError("指定的视频流不存在")
    if not (video or audio):
        raise ValueError(f"缺少有效音视频流 {path}")
    video, audio = video or {}, audio or {}
    still = path.suffix.lower() in STILLS and bool(video)
    duration = 0
    for obj in (data.get("format", {}), video, audio):
        try:
            duration = float(obj.get("duration", 0))
            if duration > 0:
                break
        except ValueError:
            continue
    stat = path.stat()
    comment = data.get("format",{}).get("tags",{}).get("comment","")
    return dict(path=str(path), size=stat.st_size, modified=stat.st_mtime_ns,
                **({"proxy_profile":comment} if comment.startswith("CutBrio/") else {}),
                kind="image" if still else "video" if video else "audio",
                seconds=0 if still else duration,
                width=video.get("width"), height=video.get("height"),
                color=color.describe(video,input_transfer) if video else None,
                frame_rate=video.get("avg_frame_rate"), frames=video.get("nb_frames"),
                video=video.get("index"), audio=audio.get("index"),
                video_codec=video.get("codec_name"), audio_codec=audio.get("codec_name"),
                sample_rate=audio.get("sample_rate"), channels=audio.get("channels"))


@lru_cache(maxsize=128)
def _source_info(path, video_index, input_transfer, identity):
    return probe(path, video_index, input_transfer)


def source_info(file, video_index=None, input_transfer=None):
    """Reuse input headers only. Relink, explicit probes and output validation stay fresh."""
    path = Path(file).expanduser().resolve(strict=True)
    stat = path.stat()
    identity = (stat.st_ino, stat.st_size, stat.st_mtime_ns, native.CORE)
    return deepcopy(_source_info(str(path), video_index, input_transfer, identity))


@contextmanager
def output_file(file, allowed):
    """Keep an unfinished file private and refuse collisions even on final publish."""
    target = Path(file).expanduser().resolve()
    if target.suffix.lower() not in allowed:
        raise ValueError("输出扩展名须为 " + ", ".join(sorted(allowed)))
    if target.exists():
        raise FileExistsError(f"目标已存在 {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{uuid.uuid4().hex}.partial{target.suffix}")
    try:
        yield tmp
        if cancelled and cancelled():
            raise InterruptedError("任务取消")
        if os.name == "nt":
            tmp.rename(target)
        else:
            os.link(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


@lru_cache(maxsize=256)
def _package_digest(path, size, mtime_ns, ctime_ns, inode):
    # A frame render may check the same asset hundreds of times.
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_asset(asset):
    path = Path(asset["path"])
    stat = path.stat()
    if stat.st_size == asset["size"]:
        expected = asset.get("package_sha256")
        if expected:
            if _package_digest(path, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino) == expected:
                return
        elif stat.st_mtime_ns == asset["modified"]:
            return
    raise ValueError("源文件发生变化，请重新登记或重连 " + asset["path"])


@color.retry_on_cpu
def read_source(path, output, start=0, seconds=1, max_side=None, video_index=None, input_transfer=None):
    """Sample at source seconds. Optionally limit the long side of the picture."""
    info = source_info(path, video_index, input_transfer)
    number(start, 0)
    number(seconds, 0.000001)
    with output_file(output, {".png", ".wav", ".mp4"}) as tmp:
        args = ["-ss", start, "-protocol_whitelist", "file", "-i", info["path"]]
        suffix = tmp.suffix.lower()
        if suffix == ".wav":
            args += ["-vn", "-t", seconds, "-c:a", "pcm_s16le"]
        elif info["video"] is None:
            if suffix == ".png":
                raise ValueError("素材没有画面")
            args += ["-vn", "-t", seconds, "-c:a", "aac"]
        else:
            vf = color.resize(max_side) if max_side is not None else []
            vf += color.filters(info)
            args = [*color.device_args(vf), *args, "-map", f"0:{info['video']}"]
            if suffix == ".png":
                vf.append(color.PNG)
                args += ["-an", "-frames:v", 1, "-update", 1, "-compression_level", 2]
            else:
                vf += ["format=rgba", "pad=ceil(iw/2)*2:ceil(ih/2)*2", color.ENCODE]
                args += ["-map", "0:a:0?", "-t", seconds, *color.TAGS, "-c:v", "libx264", "-c:a", "aac"]
            if vf:
                args += ["-vf", ",".join(vf)]
        ffmpeg([*args, tmp])
        result = probe(tmp)
        if suffix == ".mp4" and info["video"] is not None and not color.tagged_sdr(result):
            raise ValueError("取样输出未通过 SDR BT.709 检查")
    result["path"] = str(Path(output).expanduser().resolve())
    if suffix != ".wav" and info["video"] is not None:
        result["conversion"] = color.report(info)
    return result
