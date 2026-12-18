"""Shared frame, preview, mix and delivery renderer. All graph syntax is generated here."""
from pathlib import Path
from tempfile import TemporaryDirectory

from . import color
from .media import check_asset, ffmpeg, number, output_file, probe
from .properties import effect_filter, srt_data, timecode
from .timeline import duration, end, grouped_clips, validate
from . import performance


def ass_color(rgb):
    return "&H00" + rgb[4:] + rgb[2:4] + rgb[:2]


def write_ass(s, path, captions):
    width, height, fps = s["width"], s["height"], s["fps"]
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
"""
    styles, events = [], []
    for i, c in enumerate(captions):
        d = c["style"]
        font = d.get("font", "Microsoft YaHei")
        size = d.get("size", max(14, round(min(width, height) * 0.058)))
        color = ass_color(d.get("color", "FFFFFF"))
        stroke = ass_color(d.get("outline_color", "000000"))
        bold, italic = -int(d.get("bold", False)), -int(d.get("italic", False))
        outline, shadow = d.get("outline", 2), d.get("shadow", 0)
        border = 3 if d.get("box") else 1
        align, margin = d.get("align", 2), d.get("margin", round(height*0.08))
        styles.append(f"Style: s{i},{font},{size},{color},{color},{stroke},&H80000000,"
                      f"{bold},{italic},0,0,100,100,0,0,{border},{outline},{shadow},{align},8,8,{margin},1")
        tags = ""
        if "x" in d or "y" in d:
            tags += f"\\pos({d.get('x', width//2)},{d.get('y', height//2)})"
        if d.get("fade_in") or d.get("fade_out"):
            tags += f"\\fad({round(d.get('fade_in',0)*1000/fps)},{round(d.get('fade_out',0)*1000/fps)})"
        body = c["text"].replace("\\", "＼").replace("{", "｛").replace("}", "｝")
        body = r"\N".join(body.splitlines())
        if tags:
            body = "{" + tags + "}" + body
        a = timecode(c["start"]/fps, True)
        b = timecode(end(c)/fps, True)
        events.append(f"Dialogue: {i},{a},{b},s{i},,0,0,0,,{body}")
    path.write_text(header + "\n".join(styles) + "\n[Events]\n"
                    "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
                    + "\n".join(events) + "\n", encoding="utf-8")


def expression(c, field, clock, default):
    keys = c["keys"].get(field)
    if not keys:
        return str(c["props"].get(field, default))
    points = keys["points"]
    clock = f"({clock}+{c['phase']})"
    value = str(points[-1][1])
    for (a, x), (b, y) in reversed(list(zip(points, points[1:]))):
        u = f"(({clock}-{a})/{b-a})"
        if keys["easing"] == "smooth":
            u = f"({u}*{u}*(3-2*{u}))"
        if keys["easing"] == "hold":
            u = "0"
        value = f"if(lt({clock},{b}),{x}+({y-x})*{u},{value})"
    return f"if(lt({clock},{points[0][0]}),{points[0][1]},{value})"


def chain(c, kind):
    for item in c["effects"]:
        if "type" in item:
            if item["type"]==kind=="audio" and not item.get("bypass"):
                from .sound import audio_fx
                yield audio_fx(item)
            continue
        media_type, spec = effect_filter(item["name"], item.get("params", {}))
        if kind == media_type and not item.get("bypass"):
            yield spec


def video_filters(s, c, asset, origin):
    w, h, fps = s["width"], s["height"], s["fps"]
    d, pre = c["props"], c.get("dissolve", 0)
    length = c["length"] + pre
    lead = c.get("_lead", 0)
    offset = c["start"] - pre - origin
    filters = []
    if c["reverse"]:
        filters.append("reverse")
    # Input -ss already offsets timestamps. Keep sub-frame offsets when resampling.
    timestamp = "PTS" if not c["reverse"] and c["speed"] == 1 else "(PTS-STARTPTS)"
    filters.extend([f"setpts={timestamp}/{c['speed']}", f"fps={fps}:round=near:start_time=0",
                    f"tpad=stop_mode=clone:stop_duration={(length+lead)/fps:.10f}",
                    f"trim=start_frame={lead}:end_frame={lead+c.get('_limit',length)}",
                    f"settb=1/{fps}", "setpts=N", "setsar=1"])
    if "crop" in d:
        x, y, cw, ch = d["crop"]
        filters.append(f"crop={cw}:{ch}:{x}:{y}:exact=1")
    if d.get("mirror"):
        filters.append("hflip")
    if d.get("flip"):
        filters.append("vflip")
    fit = d.get("fit", "contain")
    if fit == "stretch":
        filters.append(f"scale={w}:{h}")
    elif fit != "native":
        mode = "increase" if fit == "cover" else "decrease"
        filters.append(f"scale={w}:{h}:force_original_aspect_ratio={mode}")
        if fit == "cover":
            filters.append(f"crop={w}:{h}")
    filters += ["setsar=1", *color.filters(asset)]
    if any(k in d for k in ("brightness", "saturation", "contrast")):
        filters.append(f"eq=brightness={d.get('brightness',0)}:contrast={d.get('contrast',1)}:"
                       f"saturation={d.get('saturation',1)}")
    if "hue" in d:
        filters.append(f"hue=h={d['hue']}")
    if d.get("invert"):
        filters.append("negate")
    if d.get("blur"):
        filters.append(f"gblur=sigma={d['blur']}")
    if d.get("sharpen"):
        filters.append(f"unsharp=la={d['sharpen']}")
    if d.get("pixelate", 1) > 1:
        n = d["pixelate"]
        filters.append(f"pixelize=w={n}:h={n}")
    filters += list(chain(c, "video"))
    filters.append("format=rgba")
    if d.get("border"):
        b = d["border"]
        filters.append(f"pad=iw+{2*b}:ih+{2*b}:{b}:{b}:color=0x{d.get('border_color','FFFFFF')}")
    if d.get("mask") == "ellipse" or "opacity" in c["keys"]:
        alpha = expression(c, "opacity", f"N-{pre}", 1)
        if d.get("mask") == "ellipse":
            alpha += "*lte(pow((X-W/2)/(W/2),2)+pow((Y-H/2)/(H/2),2),1)"
        filters += ["format=gbrap", f"geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='alpha(X,Y)*({alpha})'"]
    elif "opacity" in d:
        filters.append(f"colorchannelmixer=aa={d['opacity']}")
    if d.get("rotation") or "rotation" in c["keys"]:
        angle = expression(c, "rotation", f"n-{pre}", 0)
        size = "ceil(hypot(iw,ih)/2)*2"
        filters.append(f"rotate=angle='({angle})*PI/180':ow='{size}':oh='{size}':c=black@0")
    if pre:
        filters.append(f"fade=t=in:s=0:n={pre}:alpha=1")
    if d.get("fade_in"):
        filters.append(f"fade=t=in:s={pre}:n={d['fade_in']}:alpha=1")
    if d.get("fade_out"):
        filters.append(f"fade=t=out:s={max(0,length-d['fade_out'])}:n={d['fade_out']}:alpha=1")
    if "scale" in d or "scale" in c["keys"]:
        factor = expression(c, "scale", f"n-{pre}", 1)
        filters.append(f"scale=w='max(1,round(iw*({factor})))':h='max(1,round(ih*({factor})))':eval=frame")
    filters += ["setsar=1", f"setpts=PTS+{offset}"]
    return ",".join(filters)


def audio_filters(s, c, track, origin):
    fps, d = s["fps"], c["props"]
    # Round absolute endpoints, not each adjacent duration independently.
    start = round(c["start"] * 48000 / fps)
    length = round(end(c) * 48000 / fps) - start
    delay = start - round(origin * 48000 / fps)
    filters = ["asetpts=PTS-STARTPTS", "aresample=48000", "aformat=channel_layouts=stereo:sample_fmts=fltp"]
    if c["reverse"]:
        filters.append("areverse")
    speed = c["speed"]
    while speed < 0.5 or speed > 2:
        part = 0.5 if speed < 0.5 else 2
        filters.append(f"atempo={part}")
        speed /= part
    if speed != 1:
        filters.append(f"atempo={speed}")
    if d.get("mono"):
        filters.append("pan=stereo|c0=0.5*c0+0.5*c1|c1=0.5*c0+0.5*c1")
    if d.get("pan"):
        p = d["pan"]
        filters.append(f"pan=stereo|c0={min(1,1-p)}*c0|c1={min(1,1+p)}*c1")
    gain = expression(c, "gain", f"t*{fps}", 0)
    filters.append(f"volume='pow(10,({gain})/20)':eval=frame")
    from .sound import audio_stage
    filters += audio_stage(c)
    filters += [f"apad=whole_len={length}", f"atrim=end_sample={length}"]
    for direction in ("in", "out"):
        frames = d.get("fade_" + direction, 0)
        if frames:
            samples = min(length, round(frames*48000/fps))
            at = 0 if direction == "in" else length-samples
            filters.append(f"afade=t={direction}:ss={at}:ns={samples}")
    filters.append(f"adelay={delay}S:all=1")
    return ",".join(filters)


def picture_window(c, start, stop, fps):
    """Seek plain forward clips without changing their keyframe clock or fade end."""
    pre = c.get("dissolve", 0)
    skip = max(0, start - c["start"] - 2)
    if (skip and not c["reverse"] and c["speed"] == 1 and not pre
            and not c["props"].get("fade_in") and not list(chain(c, "video"))):
        # Keep the same decode seek and fps rounding. Drop preroll before scaling,
        # LUT conversion and composition, preserving the timeline animation phase.
        lead = 0 if c["props"].get("fade_out") else 2
        c = dict(c, offset=c["offset"] + skip/fps, phase=c["phase"] + skip+lead,
                 start=c["start"] + skip+lead, length=c["length"] - skip-lead, _lead=lead)
    return dict(c, _limit=min(stop, end(c)) - c["start"] + pre)


def graph(s, start, stop, folder, video, audio, preview, sheet=None, encode=False):
    fps, w, h = s["fps"], s["width"], s["height"]
    inputs, lines, captions = [], [], []
    overlays = []
    grouped = grouped_clips(s)
    for track in s["tracks"]:
        if track["muted"]:
            continue
        for c in grouped.get(track["id"], ()):
            if not c["enabled"] or end(c) <= start or c["start"]-c.get("dissolve",0) >= stop:
                continue
            if audio and (c.get("cues") or c.get("layer")=="sound"):
                from .cues import tied,materialize
                items=tied(c,fps) if c.get("cues") else [c]
                for item in items:
                    if item["audio"] and end(item)>start and item["start"]<stop:
                        overlays.append((track,item,materialize(s,item,folder),False,True))
            if c["kind"] == "text":
                captions.append(c)
                continue
            if "layer" in c:
                if audio and c["layer"]=="nested" and c["audio"]:
                    from .sequence import view
                    sub = view(s,c["sequence"])
                    if s.get("_depth",0)>10:
                        raise ValueError("嵌套循环")
                    wav = folder/f"sub{len(overlays)}.wav"
                    render(dict(sub,_depth=s.get("_depth",0)+1),wav,c["phase"],c["length"])
                    overlays.append((track,dict(c,offset=0),probe(wav),False,True))
                continue
            asset = s["assets"][c["asset"]]
            if preview and asset.get("proxy") and not audio:
                asset = color.preview_asset(asset)
            picture = video and c["kind"] == "video"
            sound = audio and c["audio"] and asset["audio"] is not None and c["start"] < stop
            if picture:
                overlays.append((track, picture_window(c, start, stop, fps), asset, True, False))
            if sound:
                overlays.append((track, c, asset, False, True))
    # Audio filters can need earlier samples. Do not draw blank video during audio preroll.
    origin = min([start] + [c["start"]-c.get("dissolve",0) for _,c,_,picture,_ in overlays if picture])
    audio_origin = min([start] + [c["start"] for _,c,_,_,sound in overlays if sound])
    frames = stop-origin
    pictures = [(c,a) for _,c,a,pic,_ in overlays if pic]
    direct = performance.base_length(s, pictures, origin, stop)
    cuts = []
    if video and not direct:
        lines.append(f"color=c=0x{s['background']}:s={w}x{h}:r={fps},trim=end_frame={frames},format=rgba[base]")
    if audio:
        samples = round(stop * 48000 / fps) - round(audio_origin * 48000 / fps)
        lines.append(f"anullsrc=r=48000:cl=stereo,atrim=end_sample={samples}[silent]")
    base, mix, idx = "base", {}, 0
    sources = {}
    decode_threads = performance.decode_threads(len(pictures))
    for track, c, asset, picture, sound in overlays:
        check_asset(asset)
        for stream in ("video", "audio"):
            if (stream == "video" and not picture) or (stream == "audio" and not sound):
                continue
            pre = c.get("dissolve", 0) if stream == "video" else 0
            lead = c.get("_lead",0)
            seconds = (c["length"]+pre+lead)*c["speed"]/fps
            if stream == "video" and not c["reverse"]:
                seconds = min(seconds, (c["_limit"]+lead+2)*c["speed"]/fps + .1)
            seek = max(0, c["offset"]-pre*c["speed"]/fps)
            if asset["kind"] == "image":
                inputs += ["-loop", "1", "-framerate", fps]
                seconds = (c["_limit"]+lead)/fps
                seek = 0
            # Audio and video of a linked clip can share one demuxer only when
            # their input windows coincide. Dissolves and seeks can differ.
            key = (c["id"],asset["path"],seek,seconds)
            if key not in sources:
                sources[key] = len(sources)
                if picture and len(pictures)==1 and performance.use_nvdec(asset,c,fps):
                    inputs += ["-hwaccel", "cuda"]
                inputs += ["-threads", str(decode_threads if picture else 2), "-ss", f"{seek:.10f}",
                           "-t", f"{seconds:.10f}", "-protocol_whitelist", "file", "-i", asset["path"]]
            tag = f"[{sources[key]}:{asset[stream]}]"
            if stream == "video":
                if "-hwaccel" in inputs:
                    tag += "format=yuv420p10le,"
                joining = len(cuts) < direct
                zero = c["start"] if joining else origin
                lines.append(tag + video_filters(s, c, asset, zero) + f"[v{idx}]")
                if joining:
                    cuts.append(f"[v{idx}]")
                    if direct == 1:
                        base = f"v{idx}"
                    elif len(cuts) == direct:
                        lines.append("".join(cuts) + f"concat=n={direct}:v=1:a=0,settb=1/{fps},setpts=N[base]")
                    idx += 1
                    continue
                clock = f"n-1+{origin}-{c['start']}"
                x = expression(c, "x", clock, 0)
                y = expression(c, "y", clock, 0)
                first, last = c["start"]-origin-pre, end(c)-origin
                lines.append(f"[{base}][v{idx}]overlay=x='(W-w)/2+({x})':y='(H-h)/2+({y})':"
                             f"enable='between(n,{first},{last-1})':format=rgb:eof_action=pass"
                             f":repeatlast=0[b{idx}]")
                base = f"b{idx}"
            else:
                lines.append(tag + audio_filters(s, c, track, audio_origin) + f"[a{idx}]")
                mix.setdefault(track["id"],[]).append(f"[a{idx}]")
            idx += 1
    if video:
        final = [f"settb=1/{fps}", f"setpts=N+{origin}"]
        if captions:
            write_ass(s, folder/"titles.ass", captions)
            final.append("ass=filename=titles.ass")
        final.extend([f"trim=start_frame={start-origin}:end_frame={frames}", "setpts=N"])
        if sheet:
            samples, columns, thumb = sheet
            rows = (len(samples)+columns-1)//columns
            height = max(2, round(thumb*h/w))
            if columns*thumb > 8192 or rows*height > 8192:
                raise ValueError("拼图过大，请缩小单格宽度或减少帧数")
            select = "+".join(f"eq(n,{n-start})" for n in samples)
            final.extend([f"select='{select}'", f"scale={thumb}:{height}", "setsar=1",
                          f"tile={columns}x{rows}:nb_frames={len(samples)}"])
        elif preview and max(w, h) > 960:
            final.append("scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2")
        final.append(color.ENCODE if encode else color.PNG)
        lines.append(f"[{base}]" + ",".join(final) + "[picture]")
    if audio:
        a = round(start*48000/fps) - round(audio_origin*48000/fps)
        b = round(stop*48000/fps) - round(audio_origin*48000/fps)
        from .sound import route
        final_mix = route(s,mix,lines)
        lines.append(final_mix+f"atrim=start_sample={a}:end_sample={b},asetpts=PTS-STARTPTS[sound]")
    (folder/"timeline.txt").write_text(";\n".join(lines), encoding="utf-8")
    return [*color.device_args(lines), *inputs]


def sheet_image(args, work, dest, inspect=False):
    args = [*args, "-filter_complex_threads", 2, "-/filter_complex", "timeline.txt",
            "-map", "[picture]", "-frames:v", 1, "-update", 1]
    key = performance.preview_key(args, Path(work), "sheet" if inspect else "cell")
    cached = performance.previews.get(key)
    if cached is not None:
        payload, info = cached
        dest.write_bytes(payload)
        return info
    ffmpeg([*args, dest], work)
    info = probe(dest) if inspect else None
    performance.previews.put(key, dest, info)
    return info


@color.retry_on_cpu
def contact_sheet(s, output, frames, columns, width):
    """Render specified project frames into one PNG in row-major order."""
    validate(s)
    if not isinstance(frames, list) or not 1 <= len(frames) <= 36:
        raise ValueError("frames 需要 1 到 36 个升序工程帧号")
    last = -1
    for point in frames:
        last = number(point, last+1, duration(s)-1, True)
    columns = min(number(columns, 1, 12, True), len(frames))
    number(width, 32, 1024, True)
    from .raster import advanced, Canvas
    complex_layers = advanced(s)
    sparse = last - frames[0] > len(frames)*s["fps"]
    if complex_layers or sparse:
        from PIL import Image
        h = max(2,round(width*s["height"]/s["width"]))
        rows = (len(frames)+columns-1)//columns
        if width*columns>8192 or rows*h>8192:
            raise ValueError("拼图过大")
        img = Image.new("RGB",(width*columns,rows*h))
        canvas = Canvas(True)
        try:
            with TemporaryDirectory(prefix="cutbrio-") as work:
                for i,n in enumerate(frames):
                    if complex_layers:
                        cell = canvas.draw(s,n).resize((width,h))
                    else:
                        dest = Path(work)/f"{i}.png"
                        args = graph(s,n,n+1,Path(work),True,False,False,([n],1,width))
                        sheet_image(args, work, dest)
                        with Image.open(dest) as im:
                            cell = im.convert("RGB")
                    img.paste(cell,(i%columns*width,i//columns*h))
            with output_file(output,{".png"}) as tmp:
                img.save(tmp)
        finally:
            canvas.close()
        return dict(path=str(Path(output).resolve()),frames=frames,columns=columns,width=img.width,height=img.height)
    with output_file(output, {".png"}) as tmp:
        with TemporaryDirectory(prefix="cutbrio-") as work:
            args = graph(s, frames[0], last+1, Path(work), True, False, False,
                         (frames, columns, width))
            info = sheet_image(args, work, tmp, inspect=True)
    return dict(path=str(Path(output).resolve()), frames=frames, columns=columns,
                width=info["width"], height=info["height"])


@color.retry_on_cpu
def render(s, output, start=0, length=None, preview=False, crf=18, bitrate=None):
    validate(s)
    number(start, 0, integer=True)
    number(crf, 0, 51, True)
    from .raster import advanced, composite
    suffix = Path(output).suffix.lower()
    if suffix==".mov" or (suffix in (".mp4",".png") and (advanced(s) or preview and any(
            color.preview_asset(a) is not a for a in s["assets"].values()))):
        stop = start+1 if suffix==".png" else duration(s) if length is None else start+number(length,1,integer=True)
        return composite(s,output,start,stop,preview,crf,bitrate)
    with output_file(output, {".mp4", ".png", ".wav", ".srt"}) as tmp:
        suffix = tmp.suffix.lower()
        if suffix == ".srt":
            if start or length is not None:
                raise ValueError("SRT 只支持全片")
            tmp.write_text(srt_data(s), encoding="utf-8-sig")
        else:
            if suffix == ".png":
                length = 1
            stop = duration(s) if length is None else start + number(length, 1, integer=True)
            if stop <= start or stop > duration(s):
                raise ValueError(f"请求区间超出时间线，共 {duration(s)} 帧")
            with TemporaryDirectory(prefix="cutbrio-") as work:
                args = graph(s, start, stop, Path(work), suffix != ".wav", suffix != ".png", preview,
                             encode=suffix == ".mp4")
                args += ["-filter_complex_threads", 2, "-/filter_complex", "timeline.txt"]
                if suffix == ".png":
                    args += ["-map", "[picture]", "-frames:v", 1, "-update", 1]
                elif suffix == ".wav":
                    args += ["-map", "[sound]", "-ar",s.get("sample_rate",48000), "-c:a", "pcm_s16le"]
                else:
                    args += ["-map", "[picture]", "-map", "[sound]", "-c:v", "libx264",
                             *color.TAGS, "-pix_fmt", "yuv420p", "-preset", "veryfast" if preview else "medium",
                             "-crf", 25 if preview else crf, "-c:a", "aac", "-b:a", "192k",
                             "-movflags", "+faststart"]
                    if bitrate:
                        i = args.index("-crf")
                        args[i:i+2] = ["-b:v",number(bitrate,1000,integer=True)]
                key = None
                if suffix==".png" or (preview and suffix==".mp4"):
                    key = performance.preview_key(args, Path(work), suffix)
                cached = performance.previews.get(key)
                if cached is None:
                    ffmpeg([*args, tmp], work)
                    info = probe(tmp)
                else:
                    payload, info = cached
                    tmp.write_bytes(payload)
            if suffix == ".mp4" and not color.tagged_sdr(info):
                raise ValueError(f"导出未通过 SDR BT.709 色彩标记检查 {info['color']}")
            if suffix == ".mp4" and (info["audio"] is None or int(info["frames"] or 0) != stop-start):
                raise ValueError(f"输出校验失败，期望 {stop-start} 帧，实际 {info['frames']}")
            if key is not None and cached is None:
                performance.previews.put(key,tmp,info)
    if suffix == ".srt":
        return {"path": str(Path(output).resolve())}
    return dict(path=str(Path(output).resolve()), start=start, stop=stop,
                cache_hit=cached is not None, decoder="nvdec" if "-hwaccel" in args else "cpu",
                frames=info["frames"], seconds=info["seconds"], video=info["video_codec"],
                audio=info["audio_codec"], width=info["width"], height=info["height"], color=info["color"])
