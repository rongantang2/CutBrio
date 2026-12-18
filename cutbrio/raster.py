"""CPU composition shared by frame inspection, transparent output and full renders."""
from contextlib import ExitStack
from collections import OrderedDict
import json
from pathlib import Path
from math import sin, cos, radians, hypot, ceil
import os
import random
import tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops, ImageOps, ImageEnhance, ImageColor
from .layers import value, transform
from .sequence import view, source_at
from .timeline import members, end
from .media import number, check_asset, output_file
from . import color, native

BIC = Image.Resampling.BICUBIC


def rgba(v):
    return ImageColor.getcolor("#"+v.lstrip("#"),"RGBA")


def size(s):
    return s["width"],s["height"]


def empty(s, color=None):
    return Image.new("RGBA",size(s),color)


def text_image(s,c,f,cells=None):
    d = c["style"]
    w,h = size(s)
    font = d.get("font","Microsoft YaHei")
    if font in ("Microsoft YaHei","微软雅黑"):
        font = str(Path(os.getenv("WINDIR","C:/Windows"))/"Fonts"/("msyhbd.ttc" if d.get("bold") else "msyh.ttc"))
    try:
        face = ImageFont.truetype(font,d.get("size",max(14,round(min(w,h)*.058))))
    except OSError:
        face = ImageFont.truetype("arial.ttf",d.get("size",24))
    gap = d.get("spacing",0)
    margin = d.get("margin",round(.08*h))
    x,y,bw,bh = c.get("box_rect",[8,margin,w-16,h-2*margin])
    lines = [""]
    for ch in c["text"]:
        if ch=="\n" or lines[-1] and face.getlength(lines[-1]+ch)+len(lines[-1])*gap>bw:
            lines.append("")
        if ch!="\n":
            lines[-1] += ch
    lh = sum(face.getmetrics())+d.get("leading",0)
    ax,ay = (d.get("align",2)-1)%3/2,1-(d.get("align",2)-1)//3/2
    y0 = d.get("y",y+bh*ay)-lh*len(lines)*ay
    img = empty(s)
    draw = ImageDraw.Draw(img)
    n = 0
    for row,line in enumerate(lines):
        width = face.getlength(line)+max(0,len(line)-1)*gap
        xx,yy = d.get("x",x+bw*ax)-width*ax,y0+lh*row
        if d.get("box"):
            b = d.get("padding",3)
            draw.rounded_rectangle((xx-b,yy-b,xx+width+b,yy+lh+b),d.get("radius",0),rgba(d.get("box_color","000000")))
        for ch in line:
            color = d.get("color","FFFFFF")
            for a,b,start,stop in c.get("highlight",{}).get("ranges",[]):
                if a<=n<b and start<=f<stop:
                    color = c["highlight"].get("color","FFFF00")
            alpha = 255
            if "reveal" in c:
                r = c["reveal"]
                z = max(0,min(1,(f-n*r["delay"])/r["duration"]))
                alpha = round(255*(r.get("from",0)*(1-z)+r.get("to",1)*z))
            draw.text((xx,yy),ch,font=face,fill=(*rgba(color)[:3],alpha),stroke_width=d.get("outline",1),
                      stroke_fill=(*rgba(d.get("outline_color","000000"))[:3],alpha))
            if cells is not None:
                advance=face.getlength(ch)+gap
                pad=d.get("outline",1)+2
                ox,oy=round(xx)-pad,round(yy)-pad
                tw,th=ceil(face.getlength(ch))+2*pad,lh+2*pad
                tile=Image.new("RGBA",(tw,th))
                ImageDraw.Draw(tile).text((xx-ox,yy-oy),ch,font=face,fill=(*rgba(color)[:3],alpha),
                        stroke_width=d.get("outline",1),stroke_fill=(*rgba(d.get("outline_color","000000"))[:3],alpha))
                cells.append((tile,(ox+tw/2,oy+th/2),advance,ch))
            xx += face.getlength(ch)+gap
            n += 1
    if d.get("shadow"):
        under = empty(s,rgba(d.get("shadow_color","000000")))
        under.putalpha(img.getchannel("A").filter(ImageFilter.GaussianBlur(d.get("feather",0))))
        base = empty(s)
        base.alpha_composite(under,tuple(d.get("shadow_offset",[d["shadow"]]*2)))
        base.alpha_composite(img)
        img = base
    return img


def path_points(obj):
    pts = obj["points"]
    out = [tuple(pts[0])]
    handles = obj.get("handles",{})
    for i in range(len(pts)-1+int(obj.get("closed",False))):
        j = (i+1)%len(pts)
        a,b = pts[i],pts[j]
        u = handles.get(str(i),{}).get("out")
        v = handles.get(str(j),{}).get("in")
        if u or v:
            for step in range(1,17):
                z = step/16
                out.append(tuple(x*(1-z)**3+3*(x+dx)*z*(1-z)**2+3*(y+dy)*z*z*(1-z)+y*z**3
                                 for x,y,dx,dy in zip(a,b,u or [0,0],v or [0,0])))
        else:
            out.append(tuple(b))
    if "trim" in obj:
        a,b = obj["trim"]
        dense = [tuple(x+(y-x)*i/100 for x,y in zip(p,q)) for p,q in zip(out,out[1:]) for i in range(100)]+out[-1:]
        out = dense[round(a*(len(dense)-1)):round(b*(len(dense)-1))+1]
    return out


def mask(s,obj,stack=()):
    pool = s["objects"]
    out = Image.new("L",size(s))
    kind = obj["kind"]
    if "paths" in obj:
        for i,key in enumerate(obj["paths"]):
            if key in stack:
                raise ValueError("路径循环")
            child = mask(s,pool[key],stack+(key,))
            mode = obj.get("mode","union")
            out = child if i==0 else {"union":ImageChops.lighter,"subtract":ImageChops.subtract,
                    "intersect":ImageChops.darker,"xor":ImageChops.difference}[mode](out,child)
    elif kind=="H12":
        out = mask(s,pool[obj["path"]])
    else:
        draw = ImageDraw.Draw(out)
        pts = path_points(obj)
        if kind in ("H19","H20","H21"):
            r = obj["radius"]
            draw.line(pts,255,width=2*r,joint="curve")
            for x,y in pts:
                draw.ellipse((x-r,y-r,x+r,y+r),fill=255)
        elif obj.get("radius") and obj.get("shape")=="rect":
            draw.rounded_rectangle((pts[0],pts[2]),obj["radius"],fill=255)
        elif len(pts)>=3:
            draw.polygon(pts,255)
        elif len(pts)>1:
            draw.line(pts,255,width=obj.get("width",1))
    e = int(obj.get("expand",0))
    if e:
        out = out.filter((ImageFilter.MaxFilter if e>0 else ImageFilter.MinFilter)(abs(e)*2+1))
    if obj.get("invert"):
        out = ImageOps.invert(out)
    if obj.get("feather"):
        out = out.filter(ImageFilter.GaussianBlur(obj["feather"]))
    return out


def draw_paths(s,c,img,get,n):
    alpha = None
    for key in c.get("shapes",[]):
        obj = s["objects"][key]
        if obj.get("grouped") or obj.get("hidden"):
            continue
        m = mask(s,obj)
        if obj.get("trajectory"):
            _,dx,dy = min(obj["trajectory"],key=lambda r:abs(r[0]-n))
            m = m.transform(m.size,Image.Transform.AFFINE,(1,0,-dx,0,1,-dy))
        kind = obj["kind"]
        if kind=="H12":
            if alpha is None:
                alpha = m if obj.get("mode")!="subtract" else ImageOps.invert(m)
            else:
                alpha = {"add":ImageChops.lighter,"subtract":ImageChops.subtract,"intersect":ImageChops.darker,
                         "xor":ImageChops.difference}[obj.get("mode","intersect")](alpha,m)
            continue
        if kind=="H20":
            img.paste((0,0,0,0),mask=m)
            continue
        if kind=="H21":
            x,y = obj["points"][0]
            u,v = obj["origin"]
            ink = empty(s)
            ink.alpha_composite(get(obj["source"]),(round(x-u),round(y-v)))
        else:
            fill = obj.get("fill",obj.get("color","FFFFFF"))
            if isinstance(fill,list):
                a,b = [rgba(color) for color in fill]
                line = Image.new("RGBA",(img.width,1))
                line.putdata([tuple(round(i+(j-i)*x/(img.width-1)) for i,j in zip(a,b)) for x in range(img.width)])
                ink = line.resize(img.size)
            else:
                ink = empty(s,rgba(fill))
        ink.putalpha(ImageChops.multiply(m,ink.getchannel("A")))
        if obj.get("stroke"):
            ImageDraw.Draw(ink).line(path_points(obj),rgba(obj["stroke"]),width=obj["width"],joint="curve")
        for i in range(number(obj.get("count",1),1,256,True)):
            off = tuple(round(v*i) for v in obj.get("step",[0,0]))
            img.alpha_composite(ink.rotate(obj.get("angle",0)*i),off)
    if alpha is not None:
        img.putalpha(ImageChops.multiply(img.getchannel("A"),alpha))
    return img


class Frames:
    """Sequential access normally uses one decoder. Seek again for out-of-order frames."""
    def __init__(self):
        self.stack = ExitStack()
        self.session = None
        self.index = -1
        self.last = None

    def close(self):
        if self.session is not None:
            self.stack.close()
            self.session = None

    def read(self,asset,seconds,rate,sampling):
        still = asset["kind"]=="image"
        sec = seconds*asset.get("rate",1)
        from fractions import Fraction
        native_rate = float(Fraction(asset["frame_rate"] or "0")) if not still else 1
        fps = max(rate,native_rate) if sampling=="nearest" else rate
        n = 0 if still else max(0,round(sec*fps))
        if n==self.index and self.last is not None:
            return self.last.copy()
        w,h = color.dimensions(asset)
        if self.session is None or n<self.index or n-self.index>max(30,fps):
            self.close()
            check_asset(asset)
            self.index = max(0,n-4)-1
            args = ["-v","error","-nostdin","-threads","2","-ss",str((self.index+1)/fps),
                    "-protocol_whitelist","file","-i",asset["path"],"-map",f"0:{asset['video']}"]
            vf = [] if still else [f"tpad=stop_mode=clone:stop_duration=0.5"]
            if not still:
                if sampling=="flow":
                    vf.append(f"minterpolate=fps={fps}:mi_mode=mci")
                elif sampling=="blend":
                    vf.append(f"minterpolate=fps={fps}:mi_mode=blend")
                else:
                    vf.append(f"fps={fps}:round=near")
            vf += [f"scale={w}:{h}", *color.filters(asset)]
            device = color.device_args(vf)
            self.hardware = bool(device)
            args[0:0] = device
            args.extend(["-vf",",".join(vf),"-pix_fmt","rgba","-f","rawvideo","pipe:1"])
            self.session = self.stack.enter_context(native.Session(args))
            self.session.start()
        while self.index<n:
            data = self.session.reader.read(w*h*4)
            if len(data)!=w*h*4:
                if self.hardware:
                    raise color.GPUError(f"硬件帧读取失败 {asset['path']} 第 {n} 帧")
                raise ValueError(f"无法解码 {asset['path']} 第 {n} 帧")
            self.index += 1
        self.last = Image.frombuffer("RGBA",(w,h),data,"raw","RGBA",0,1)
        return Image.frombuffer("RGBA",(w,h),data,"raw","RGBA",0,1)


def warp(img,quad):
    # Inverse homography, solved with pivoted Gaussian elimination.
    w,h = img.size
    rows = []
    for (x,y),(u,v) in zip(quad,[(0,0),(w,0),(w,h),(0,h)]):
        rows += [[x,y,1,0,0,0,-u*x,-u*y,u],[0,0,0,x,y,1,-v*x,-v*y,v]]
    for k in range(8):
        i = max(range(k,8),key=lambda i:abs(rows[i][k]))
        rows[i],rows[k] = rows[k],rows[i]
        rows[k] = [z/rows[k][k] for z in rows[k]]
        for j in range(8):
            if j!=k:
                rows[j] = [a-b*rows[j][k] for a,b in zip(rows[j],rows[k])]
    return img.transform((w,h),Image.Transform.PERSPECTIVE,[r[-1] for r in rows],BIC)


def fit(s,img,d):
    if "crop" in d:
        x,y,w,h = d["crop"]
        img = img.crop((x,y,x+w,y+h))
    mode = d.get("fit","contain")
    if mode!="native" and img.size!=size(s):
        img = {"contain":ImageOps.contain,"cover":ImageOps.fit,
               "stretch":lambda im,sz:im.resize(sz)}[mode](img,size(s))
    if d.get("mirror"):
        img = ImageOps.mirror(img)
    if d.get("flip"):
        img = ImageOps.flip(img)
    if d.get("border"):
        img = ImageOps.expand(img,d["border"],rgba(d.get("border_color","FFFFFF")))
    if d.get("mask")=="ellipse":
        a = Image.new("L",img.size)
        ImageDraw.Draw(a).ellipse((0,0,img.width-1,img.height-1),fill=255)
        img.putalpha(ImageChops.multiply(a,img.getchannel("A")))
    if img.size==size(s) and img.getchannel("A").getextrema()==(255,255):
        return img
    result = empty(s)
    result.alpha_composite(img,((result.width-img.width)//2,(result.height-img.height)//2))
    return result


class Canvas:
    def __init__(self,preview=False):
        self.readers = {}
        self.history = {}
        self.history_bytes = 0
        self.multiple = {}
        self.tiles = OrderedDict()
        self.tile_bytes = 0
        self.preview = preview

    def close(self):
        for reader in self.readers.values():
            reader.close()

    def cached_tile(self,key,generate):
        if key in self.tiles:
            self.tiles.move_to_end(key)
            return self.tiles[key]
        img=generate()
        size=img.width*img.height*4
        if size<=32*1024**2:
            while self.tile_bytes+size>32*1024**2 or len(self.tiles)>=256:
                old=self.tiles.popitem(last=False)[1]
                self.tile_bytes-=old.width*old.height*4
            self.tiles[key]=img
            self.tile_bytes+=size
        return img

    def remember(self,stack,c,n,img):
        key=(stack,c["id"],n)
        if key in self.history:return
        limit=100_000_000
        size=img.width*img.height*4
        if size>limit:return
        while self.history_bytes+size>limit:
            old=self.history.pop(next(iter(self.history)))
            self.history_bytes-=old.width*old.height*4
        self.history[key]=img.copy()
        self.history_bytes+=size

    def sample_layer(self,s,c,n,stack):
        key=c["id"]
        cached=self.history.get((stack,key,n))
        if cached is not None:return cached
        raw=dict(c,vfx=[],dissolve=0)
        sample=self.draw({**s,"clips":{**s["clips"],key:raw}},n,True,key,
                         stack+(key,"history"),raw_sample=True)
        self.remember(stack,c,n,sample)
        return sample

    def draw(self,s,n,alpha=False,only=None,stack=(),raw_sample=False):
        from .filters import effects, spatial
        if len(stack)>12:
            raise ValueError("嵌套过深或存在循环")
        base = empty(s,None if alpha else rgba(s["background"]))
        cache = {}
        busy = set()
        decoded = {}

        def get(key):
            if key in busy:
                raise ValueError("图层依赖循环")
            if key in cache:
                return cache[key].copy()
            busy.add(key)
            c = s["clips"][key]
            f = n-c["start"]
            if c.get("parameter_curves"):
                from .presets import evaluate
                s1,c=evaluate(s,c,f)
            else:s1=s
            for fx in c.get("effects",[]):
                if fx.get("name")=="F20" and not fx.get("bypass"):
                    rate = number(fx["params"]["fps"],.01,240)
                    f = round(int(f*rate/s["fps"])*s["fps"]/rate)
            d = c.get("props",{})
            kind = c.get("layer")
            if not -c.get("dissolve",0)<=f<c["length"] or not c["enabled"]:
                busy.remove(key)
                return empty(s)
            if "lettering" in c:
                from .typeart import render_tile
                tile,pos=render_tile(self,s,c,f)
                img=empty(s)
                img.alpha_composite(tile,pos)
                d=c["style"]
            elif "text" in c:
                if "reveal" in c or "highlight" in c:
                    img=text_image(s,c,f)
                else:
                    textkey=("text",size(s),c["text"],json.dumps(c["style"],sort_keys=True),tuple(c.get("box_rect",[])))
                    img=self.cached_tile(textkey,lambda:text_image(s,c,f)).copy()
                d = c["style"]
            elif kind=="nested":
                sub = view(s,c["sequence"])
                img = fit(s,self.draw(sub,f+c.get("phase",0),True,stack=stack+(key,)),d)
            elif kind=="adjustment":
                img = base.copy()
                if c.get("targets"):
                    img = empty(s)
                    for layer_id in c["targets"]:
                        if layer_id in cache:
                            img.alpha_composite(cache[layer_id])
            elif kind:
                img = empty(s,rgba(c["color"]) if kind=="solid" else None)
            else:
                asset = s["assets"][c["asset"]]
                if self.preview and asset.get("proxy"):
                    asset = color.preview_asset(asset)
                dec = self.readers.setdefault(stack+(key,),Frames())
                sec,method=source_at(s,c,c["start"]+f),c.get("sampling","nearest")
                token=(c["asset"],sec,method)
                if token in decoded:
                    pixels=decoded[token].copy()
                else:
                    pixels=dec.read(asset,sec,s["fps"],method)
                    group=s.get("active","Q1")
                    if group not in self.multiple:
                        from collections import Counter
                        self.multiple[group]=Counter(a.get("asset") for a in s["clips"].values())
                    if self.multiple[group][c["asset"]]>1:decoded[token]=pixels.copy()
                img=fit(s,pixels,d)
            img = draw_paths(s1,c,img,get,n)
            if c.get("particles"):
                from .filters import particles
                particles(img,c["particles"],f/s["fps"])
            def sample(other,previous=None):
                if other is not None:
                    return get(other)
                clone = {**c,"effects":[v for v in c["effects"] if v["name"]!="F18"]}
                temp = {**s,"clips":{**s["clips"],key:clone}}
                return self.draw(temp,c["start"]+previous,True,key,stack+(key,"echo"))
            img = effects(s1,c,img,f,sample)
            if c.get("matte"):
                m = c["matte"]
                ref = get(m["source"])
                a = ref.getchannel("A") if m.get("mode","alpha")=="alpha" else ref.convert("L")
                img.putalpha(ImageChops.multiply(img.getchannel("A"), ImageOps.invert(a) if m.get("invert") else a))
            if c["kind"]!="text":
                a,b = transform(s,c,f,(0,0),True)
                u,v = transform(s,c,f,(1,0),True)
                x,y = transform(s,c,f,(0,1),True)
                matrix=(u-a,x-a,a,v-b,y-b,b)
                if matrix!=(1,0,0,0,1,0) or img.getchannel("A").getextrema()!=(255,255):
                    img = img.transform(size(s),Image.Transform.AFFINE,matrix,BIC)
                if c.get("corners"):
                    img = warp(img,c["corners"])
                img = spatial(s1,c,img,f,n,warp)
            if raw_sample and only==key:
                return img
            if c.get("vfx"):
                from . import paint
                if any(o["preset"] in paint.TEMPORAL for o,_ in paint.active(c,n-c["start"])):
                    self.remember(stack,c,n,img)
                img=paint.apply(self,s,c,img,n,stack,get)
            gain = value(s,c,"opacity",f)
            if c.get("dissolve") and f<0:
                gain *= 1+f/c["dissolve"]
            if d.get("fade_in"):
                gain *= min(1,max(0,f/d["fade_in"]))
            if d.get("fade_out"):
                gain *= min(1,(c["length"]-f)/d["fade_out"])
            if gain!=1:
                img.putalpha(img.getchannel("A").point(lambda a:a*gain))
            cache[key] = img
            busy.remove(key)
            return img

        if only:
            return get(only)
        for kind in ("video","text"):
            for tr in s["tracks"]:
                if tr["kind"]!=kind or tr["muted"]:
                    continue
                for c in members(s,tr["id"]):
                    if s.get("_solo_visual",c["id"])!=c["id"]:continue
                    if not c["enabled"] or not c["start"]-c.get("dissolve",0)<=n<end(c):
                        self.readers.pop(stack+(c["id"],),Frames()).close()
                        continue
                    if ("lettering" in c and c["kind"]=="text"
                            and not any(k in c for k in ("vfx","matte","blend","shapes","keys","effects"))
                            and not any(k in c["style"] for k in ("fade_in","fade_out"))):
                        from .typeart import render_tile
                        tile,pos=render_tile(self,s,c,n-c["start"])
                        base.alpha_composite(tile,pos)
                        continue
                    img = get(c["id"])
                    mode = c.get("blend","normal")
                    if mode!="normal":
                        fun = {"screen":ImageChops.screen,"multiply":ImageChops.multiply,"add":ImageChops.add,
                               "difference":ImageChops.difference,"overlay":ImageChops.overlay,
                               "softlight":ImageChops.soft_light,"hardlight":ImageChops.hard_light,
                               "lighten":ImageChops.lighter,"darken":ImageChops.darker}[mode]
                        mixed = fun(base,img)
                        mixed.putalpha(img.getchannel("A"))
                        img = mixed
                    if img.getchannel("A").getextrema()==(255,255):
                        base=img.copy()
                    else:
                        base.alpha_composite(img)
        return base


def advanced(s):
    return any(any(not x["bypass"] and (x["strength"] or "strength" in x["params"].get("curves",{}))
                       for x in c.get("vfx",[])) or set(c).intersection(("lettering","parameter_curves","layer","advanced","mapping","sampling","links","modulators","shapes",
                  "parent","matte","blend","anchor","corners","layout","box_rect","highlight","reveal",
                  "particles","space3d","mesh","motion","tracking","lens")) or
               set(c.get("props",{})).intersection(("sx","sy","skew")) or
               any("segments" in k or "space" in k for k in c.get("keys",{}).values())
               for c in s["clips"].values() if c.get("layer")!="sound") or any("rate" in a for a in s["assets"].values())


def composite(s,output,start,stop,preview=False,crf=18,bitrate=None):
    from .render import render
    from .timeline import duration
    if not 0<=start<stop<=duration(s):
        raise ValueError("渲染区间无效")
    suffix = Path(output).suffix.lower()
    alpha = suffix==".mov"
    from .performance import composite_key,previews
    key=composite_key(s,start,stop,preview,suffix,bitrate)
    cached=previews.get(key) if key is not None else None
    if cached is not None:
        data,info=cached
        with output_file(output,{suffix}) as tmp:
            tmp.write_bytes(data)
        return dict(info,path=str(Path(output).resolve()),cache_hit=True)
    with ExitStack() as stack:
        canvas = Canvas(preview)
        stack.callback(canvas.close)
        tmp = stack.enter_context(output_file(output,{".mov",".mp4",".png"}))
        if suffix==".png":
            img = canvas.draw(s,start)
            if preview:
                img.thumbnail((960,960))
            img.save(tmp)
        else:
            work = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            audio = work/"audio.wav"
            render(s,str(audio),start,stop-start)
            args = ["-v","error","-nostdin","-n","-f","rawvideo","-pixel_format","rgba",
                    "-video_size",f"{s['width']}x{s['height']}","-framerate",str(s["fps"]),"-i","pipe:0","-i",str(audio)]
            vf = color.resize(960) if preview and max(size(s))>960 else []
            vf.append(color.ENCODE.replace("yuv420p","yuva444p10le") if alpha else color.ENCODE)
            args += ["-vf", ",".join(vf), *color.TAGS]
            if alpha:
                args += ["-c:v","prores_ks","-profile:v","4","-pix_fmt","yuva444p10le","-c:a","pcm_s16le"]
            else:
                args += ["-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart"]
                args += ["-b:v",str(number(bitrate,1000,integer=True))] if bitrate else ["-crf",str(25 if preview else crf)]
            with native.Session(args+[str(tmp)]) as enc:
                enc.start()
                # Overlap the blocking pipe write with drawing the next frame.
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(1,thread_name_prefix="cutbrio-pipe") as pipe:
                    pending=None
                    for n in range(start,stop):
                        block=canvas.draw(s,n,alpha).tobytes()
                        if pending:pending.result()
                        pending=pipe.submit(enc.writer.write,block)
                    if pending:pending.result()
                enc.finish()
        from .media import probe
        info = probe(tmp)
        if suffix!=".png" and not color.tagged_sdr(info):
            raise ValueError(f"合成输出未通过 SDR BT.709 色彩标记检查 {info['color']}")
        if suffix!=".png" and int(info["frames"])!=stop-start:
            raise ValueError("输出帧数不符")
        previews.put(key,tmp,dict(info,start=start,stop=stop))
    info.update(path=str(Path(output).resolve()),start=start,stop=stop,cache_hit=False)
    return info
