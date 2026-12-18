"""Stereo sample graph, bus routing and measurements."""
from array import array
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from . import timeline as t
from .media import number, ffmpeg, run
from .filters import target
from .sequence import assign


def audio_fx(item):
    k,p = item["name"],item["params"]
    def n(key,lo,hi,default):
        return number(p.get(key,default),lo,hi)
    freq = n("f",10,20000,1000)
    threshold = 10**(n("db",-60,0,-18)/20)
    if k=="N01":
        mode = {"peak":"equalizer","low":"bass","high":"treble"}[p.get("mode","peak")]
        out = f"{mode}=f={freq}:g={n('g',-24,24,0)}:w={n('w',.1,10,1)}"
    elif k=="N02":
        out = {"high":"highpass","low":"lowpass"}[p["mode"]]+f"=f={freq}"
    elif k=="N03":
        out = f"acompressor=threshold={threshold}:ratio={n('ratio',1,20,3)}"
    elif k=="N04":
        out = f"alimiter=limit={max(.0625,threshold)}:level=0:latency=1"
    elif k=="N05":
        out = f"agate=threshold={threshold}"
    elif k=="N06":
        return f"sidechaincompress=threshold={threshold}:ratio={n('ratio',1,20,6)}:release={n('release',1,5000,200)}"
    elif k=="N07":
        out = f"aecho=0.8:0.8:{n('delay',1,80000,180)}:{n('decay',.01,.99,.3)}"
    elif k=="N08":
        ms = n("seconds",.1,10,1.2)*1000
        delays = "|".join(str(round(ms*x)) for x in (.03,.057,.099,.16,.25,.4,.62,1))
        out = f"aecho=0.9:0.6:{delays}:0.45|0.38|0.33|0.27|0.20|0.14|0.08|0.03"
    elif k=="N09":
        out = f"rubberband=pitch={2**(n('semitones',-12,12,0)/12)}"
    elif k=="N10":
        out = f"afftdn=nr={n('reduction',.01,50,8)}:nf={n('floor',-80,-20,-50)}"
    elif k=="N11":
        out = (f"adynamicequalizer=dfrequency={freq}:tfrequency={freq}:threshold={threshold}:"
               f"mode=cutabove:range={n('reduction',1,20,6)}:dqfactor=2:tqfactor=2:attack=3:release=80")
    else:
        raise KeyError(k)
    region = item.get("region")
    if region:
        start,stop = region["start"]/region["fps"],region["stop"]/region["fps"]
        out += f":enable='between(t,{start},{stop})'"
    return out


def audio_stage(c):
    from .render import chain
    filters = []
    if "matrix" in c:
        a,b = c["matrix"]
        def row(x):
            return f"{number(x[0],-8,8)}*c0+{number(x[1],-8,8)}*c1"
        filters.append(f"pan=stereo|c0={row(a)}|c1={row(b)}")
    if "invert_channels" in c:
        a,b = [-1 if i in c["invert_channels"] else 1 for i in [0,1]]
        filters.append(f"pan=stereo|c0={a}*c0|c1={b}*c1")
    if "delay" in c:
        filters.append(f"adelay={number(c['delay'],0,integer=True)}S:all=1")
    if "start" not in c and c.get("pan"):
        p = number(c["pan"],-1,1)
        filters.append(f"pan=stereo|c0={min(1,1-p)}*c0|c1={min(1,1+p)}*c1")
    if "start" not in c and c.get("gain"):
        filters.append(f"volume={number(c['gain'],-96,24)}dB")
    filters.extend(chain(dict(c,effects=[item for item in c.get("effects",[]) if item["name"]!="N06"]),"audio"))
    return filters


def route(s,tracks,lines):
    buses = s.get("buses",{})
    nodes = {tr["id"]:tr for tr in s["tracks"] if tr["id"] in tracks}
    nodes.update(buses)
    inbox = {key:list(tracks.get(key,[])) for key in nodes}
    inbox["master"] = []
    # Each edge consumes a distinct filter pad. Topological order also rejects feedback.
    deps = {key:set() for key in nodes}
    routes = {}
    for k,obj in nodes.items():
        dest = obj.get("route","master")
        sends = [(dest,0)] + [(v["bus"],v["gain"]) for v in obj.get("sends",{}).values()]
        routes[k] = sends
        for dst,_ in sends:
            if dst!="master":
                deps[dst].add(k)
    controls = {}
    for k,obj in nodes.items():
        for fx in obj.get("effects",[]):
            if fx["name"]=="N06" and not fx.get("bypass"):
                src = fx["params"]["trigger"]
                if src in nodes:
                    deps[k].add(src)
                    controls.setdefault(k,[]).append(fx)
                    routes[src].append(("@"+k,0))
                    inbox.setdefault("@"+k,[])
    done = set()
    while deps:
        k = next((key for key,v in deps.items() if v<=done),None)
        if k is None:
            raise ValueError("音频路由存在反馈")
        del deps[k]
        done.add(k)
        if not inbox[k]:
            continue
        pads = inbox[k]
        tag = f"[mix{len(lines)}]"
        filters = [f"amix=inputs={len(pads)}:normalize=0:duration=longest"]+audio_stage(nodes[k])
        if nodes[k].get("muted"):
            filters.append("volume=0")
        lines.append("".join(pads)+",".join(filters)+tag)
        for fx,side in zip(controls.get(k,[]),inbox.get("@"+k,[])):
            new = f"[duck{len(lines)}]"
            lines.append(tag+side+audio_fx(fx)+new)
            tag = new
        targets = routes[k]
        split = [f"[send{len(lines)}x{j}]" for j in range(len(targets))]
        lines.append(tag+f"asplit={len(split)}"+"".join(split))
        for pad,(dst,gain) in zip(split,targets):
            if gain:
                new = f"[level{len(lines)}]"
                lines.append(pad+f"volume={number(gain,-96,24)}dB"+new)
                pad = new
            if (s.get("_solo_bus") and dst=="master" and k!=s["_solo_bus"]):
                lines.append(pad+"anullsink")
            else:
                inbox[dst].append(pad)
    mix = ["[silent]"]+inbox["master"]
    return "".join(mix)+f"amix=inputs={len(mix)}:normalize=0:duration=first,"


def edit(code,s,p,alloc):
    from .properties import set_
    key = p.get("id")
    if code=="U07":
        return assign(s,"buses",key or alloc("BUS"),dict(id=key,name=p["name"],gain=0,effects=[]))
    if code=="U21":
        if any(x.get("route")==key or any(v["bus"]==key for v in x.get("sends",{}).values())
               for x in [*s["tracks"],*s["buses"].values()]):
            raise ValueError("仍在使用总线")
        return s["buses"].pop(key)
    if code=="U13":
        a,b = t.get(s,p["left"]),t.get(s,p["right"])
        if not a["start"]<=p["start"]<p["stop"]<=t.end(b):
            raise ValueError("无效交叉区间")
        t.adjust(a,a["start"],p["stop"],s["fps"])
        t.adjust(b,p["start"],t.end(b),s["fps"])
        length = p["stop"]-p["start"]
        a["props"]["fade_out"] = b["props"]["fade_in"] = length
        return length
    obj = target(s,key)
    if code in ("U01","U02","U03"):
        field = "pan" if code=="U03" else "gain"
        v = number(p[field],-1,1) if field=="pan" else number(p[field],-96,24)
        if "start" in obj:
            return set_(s,alloc,key,{field:v})
        obj[field] = v
        return v
    if code=="U04":
        if type(p["muted"]) is not bool:
            raise ValueError("muted 须为布尔值")
        if "start" in obj:
            obj["audio"] = not p["muted"]
        else:
            obj["muted"] = p["muted"]
        return p["muted"]
    if code in ("U05","U06","U15"):
        field = {"U05":"matrix","U06":"invert_channels","U15":"delay"}[code]
        obj[field] = p[field]
        audio_stage(obj)
        return p[field]
    if code in ("U08","U09","U10","U11"):
        if "start" in obj:
            raise ValueError("请选择轨道或总线")
        if code=="U11":
            return obj["sends"].pop(p["send"])
        bus = p["bus"]
        if bus!="master" and bus not in s.get("buses",{}):
            raise KeyError(bus)
        if code=="U08":
            obj["route"] = bus
            return bus
        sid = p.get("send") or alloc("SEND")
        if code=="U10" and sid not in obj.get("sends",{}):
            raise KeyError(sid)
        obj.setdefault("sends",{})[sid] = dict(bus=bus,gain=number(p["gain"],-96,24))
        return sid
    if code=="U12":
        return set_(s,alloc,key,{"fade_"+p["direction"]:p["frames"]})
    if code=="U14":
        return t.slip(s,alloc,key,p["samples"]/48000)
    raise KeyError(code)


def measure(code,s,p):
    from .render import render
    from .delivery import isolate
    with TemporaryDirectory() as directory:
        wav = Path(directory)/"sample.wav"
        if p.get("asset"):
            from .media import read_source
            a = s["assets"][p["asset"]]
            read_source(a["path"],wav,p.get("source",0),p.get("seconds",a["seconds"]))
        else:
            render(isolate(s,p),wav,p.get("start",0),p.get("length"))
        if code in ("U17","U19"):
            stderr = run("ffmpeg", ["-loglevel", "info", "-hide_banner", "-nostdin", "-i", str(wav),
                                    "-af", "loudnorm=print_format=json", "-f", "null", "-"])
            data = json.JSONDecoder().raw_decode(stderr[stderr.rindex("{"):])[0]
            if code=="U19":
                gain = min(p["target"]-float(data["input_i"]),p.get("peak",-1)-float(data["input_tp"]))
                if not math.isfinite(gain):
                    raise ValueError("静音无法匹配")
                data["gain"] = gain
            return data
        raw = ffmpeg(["-i",wav,"-ac",1,"-ar",8000,"-f","s16le","pipe:1"],binary=True)
        samples = array("h",raw)
        hz = number(p.get("hz",50),1,1000,True)
        step = 8000//hz
        values = []
        for i in range(0,len(samples),step):
            part = samples[i:i+step]
            rms = math.sqrt(sum(x*x for x in part)/len(part))/32768
            values.append([i/8000,min(part)/32768,max(part)/32768,20*math.log10(max(1e-6,rms))])
        if code=="U16":
            return values
        if code=="U18":
            intervals = []
            start = None
            for sec,_,_,db in values+[[len(samples)/8000,0,0,None]]:
                match = db is not None and ((db<p["threshold"])==p.get("below",True))
                if match and start is None:
                    start = sec
                if not match and start is not None:
                    if sec-start>=p.get("minimum",.2):
                        intervals.append([start,sec])
                    start = None
            return intervals
        flux = [max(0,b[3]-a[3]) for a,b in zip(values,values[1:])]
        peaks = [values[i+1][0] for i,v in enumerate(flux) if v>p.get("rise",6)]
        gaps = sorted(b-a for a,b in zip(peaks,peaks[1:]) if .25<=b-a<=1.5)
        return dict(onsets=peaks,bpm=60/gaps[len(gaps)//2] if gaps else None)
