"""Numbered picture processors, operating in RGBA canvas coordinates."""
from math import cos, sin, radians, sqrt, pi, exp, floor
from pathlib import Path
from functools import lru_cache
from random import Random
from PIL import Image, ImageDraw, ImageChops as ch, ImageEnhance as enhance, ImageFilter as flt, ImageOps
from .raster import empty, rgba, mask, size, BIC, Canvas
from . import color, timeline as t
from .media import number
from .properties import effect_filter
from .layers import value


def target(s,key):
    if key in s["clips"]:
        return t.get(s,key)
    if key in s.get("buses",{}):
        return s["buses"][key]
    return t.track_by_id(s,key)


def processor(code,s,p,alloc):
    key = p["id"]
    if code=="E10":
        return (s["clips"].get(key) or s.get("buses",{}).get(key) or t.track_by_id(s,key,False)).get("effects",[])
    c = target(s,key)
    if code in ("E07","E08","E09"):
        return t.dissolve(s,alloc,key,0 if code=="E09" else p["frames"])
    if code in ("F14","F15"):
        mod = {k:p[k] for k in ("field","frequency","amplitude")}
        if code=="F15":
            mod["seed"] = p["seed"]
        c.setdefault("modulators",[]).append(mod)
        return mod
    chain = c.setdefault("effects",[])
    if code in ("E02","E03","E04","E05","E06"):
        i = next(i for i,v in enumerate(chain) if v.get("effect")==p["effect"])
        fx = chain[i]
        if code=="E02":
            fx["params"].update(p["params"])
            if not fx.get("type"):
                effect_filter(fx["name"],fx["params"])
        elif code=="E03":
            chain.insert(number(p["index"],0,len(chain)-1,True),chain.pop(i))
        elif code=="E04":
            fx["bypass"] = p["bypass"]
        elif code=="E05":
            chain.pop(i)
            if "parameter_curves" in c:
                c["parameter_curves"]={k:v for k,v in c["parameter_curves"].items() if v["effect"]!=fx["effect"]}
                if not c["parameter_curves"]:del c["parameter_curves"]
        else:
            fx["region"] = dict(p,fps=s["fps"])
            if fx.get("type")!="audio":
                c["advanced"] = True
        return fx
    name = p.get("name") if code=="E01" else code
    if code!="E01" and "params" not in p:
        p["params"] = {k:v for k,v in p.items() if k not in ("id","effect")}
    fx = dict(effect=p.get("effect") or alloc("FX"),name=name,params=p.get("params",{}))
    if any(v.get("effect")==fx["effect"] for v in chain):
        raise ValueError("效果编号重复")
    if name[0] in "FYN" and name[1:].isdigit():
        from .numbered import WRITES
        if name not in WRITES or name in ("F14","F15"):
            raise KeyError(name)
        fx["type"] = "audio" if name.startswith("N") else "video"
        if fx["type"]=="video":
            if c.get("kind")!="video" or "start" not in c:
                raise ValueError("需要视频层")
            c["advanced"] = True
            if name=="Y07":
                path = Path(fx["params"]["path"]).resolve(strict=True)
                lut(str(path),path.stat().st_mtime_ns)
                fx["params"]["path"] = str(path)
        else:
            from .sound import audio_fx
            if name=="N10" and "asset" in fx["params"]:
                from .sound import measure
                sample = measure("U16",s,fx["params"])
                fx["params"]["floor"] = min(-20,max(-80,sum(v[3] for v in sample)/len(sample)))
            audio_fx(fx)
    else:
        effect_filter(name,fx["params"])
    chain.append(fx)
    return fx


@lru_cache(maxsize=4)
def lut(path,stamp):
    entries = []
    dim = 0
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        row = line.partition("#")[0].split()
        if row and row[0]=="LUT_3D_SIZE":
            dim = number(int(row[1]),2,65)
        elif len(row)==3:
            entries.extend(map(float,row))
    return flt.Color3DLUT(dim,entries)


def mesh(img,point,step=16):
    w,h = img.size
    pieces = []
    for y in range(0,h,step):
        for x in range(0,w,step):
            u,v = min(x+step,w),min(y+step,h)
            pieces.append(((x,y,u,v),(*point(x,y),*point(x,v),*point(u,v),*point(u,y))))
    return img.transform(img.size,Image.Transform.MESH,pieces,BIC)


def particles(img,p,seconds):
    draw = ImageDraw.Draw(img)
    rng = Random(p["seed"])
    x,y = p["origin"]
    vx,vy = p["velocity"]
    for i in range(int(seconds*p["rate"])+1):
        age = seconds-i/p["rate"]
        dx,dy = rng.uniform(-1,1)*p.get("spread",10),rng.uniform(-1,1)*p.get("spread",10)
        if age>p["life"]:
            continue
        u,v = x+(vx+dx)*age,y+(vy+dy)*age+p.get("gravity",0)*age*age/2
        r = p.get("radius",2)
        draw.ellipse((u-r,v-r,u+r,v+r),fill=rgba(p.get("color","FFFFFF")))


def spatial(s,c,img,f,n,warp):
    w,h = img.size
    if "space3d" in c:
        p = c["space3d"]
        px,py,pz = p["position"]
        a,b,d = map(radians,p["rotation"])
        camera = next((k for k in reversed(s.get("cameras",[])) if k["start"]<=n<k["stop"]),{})
        focal = w*camera.get("lens",50)/36
        cx,cy,cz = camera.get("position",[w/2,h/2,-focal])
        tx,ty,tz = camera.get("target",[w/2,h/2,0])
        def norm(x,y,z):
            r = sqrt(x*x+y*y+z*z)
            return x/r,y/r,z/r
        i,j,k = norm(tx-cx,ty-cy,tz-cz)
        r,u,v = norm(k,0,-i)
        quad = []
        for x,y in [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]:
            y,z = y*cos(a),y*sin(a)
            x,z = x*cos(b)+z*sin(b),z*cos(b)-x*sin(b)
            x,y,z = x*cos(d)-y*sin(d)+px-cx,x*sin(d)+y*cos(d)+py-cy,z+pz-cz
            ratio = focal/max(.001,x*i+y*j+z*k)
            quad.append((w/2+(x*r+z*v)*ratio,h/2+(j*v*x+(k*r-i*v)*y-j*r*z)*ratio))
        img = warp(img,quad)
        for light in s.get("lights",[]):
            if light["start"]<=n<light["stop"]:
                tint = rgba(light["color"])
                img = Image.merge("RGBA",[band.point(lambda x:x*tint[idx]/255*light["gain"])
                                      for idx,band in enumerate(img.split()[:3])]+[img.getchannel("A")])
    if "mesh" in c:
        pins = c["mesh"]["pins"]
        def offset(x,y):
            dx = dy = weight = 0
            for a,b,u,v in pins:
                factor = 1/(.001+(u-x)**2+(v-y)**2)
                weight += factor
                dx += (a-u)*factor
                dy += (b-v)*factor
            return x+dx/weight,y+dy/weight
        img = mesh(img,offset,c["mesh"].get("step",8))
    if "lens" in c:
        a,b = c["lens"]
        def undistort(x,y):
            dx,dy = x-w/2,y-h/2
            r = 4*(dx*dx+dy*dy)/(w*w+h*h)
            factor = 1+a*r+b*r*r
            return w/2+dx*factor,h/2+dy*factor
        img = mesh(img,undistort,8)
    if c.get("motion") and f>0:
        dx,dy = [(value(s,c,k,f)-value(s,c,k,f-1))*c["motion"]/360 for k in ("x","y")]
        img = direction(img,dx,dy)
    return img


def shift(img,x,y):
    return img.transform(img.size,Image.Transform.AFFINE,(1,0,x,0,1,y),BIC)


def direction(img,x,y):
    out = img
    for n in range(1,9):
        out = Image.blend(out,shift(img,x*n/8,y*n/8),1/(n+1))
    return out


def effect(img,k,p,get,s,c,f):
    w,h = img.size
    if k in ("blur","F04"):
        return img.filter(flt.GaussianBlur(p.get("sigma",5)))
    rgb,a = img.convert("RGB"),img.getchannel("A")
    if k=="F01":
        colored = Image.new("RGBA",img.size,rgba(p["color"]))
        colored.putalpha(a)
        return Image.blend(img,colored,number(p.get("amount",1),0,1))
    if k in ("F02","key","F03"):
        if k=="F03":
            alpha = img.convert("L").point(lambda x:255 if p["low"]<=x/255<=p["high"] else 0)
        else:
            diff = ch.difference(rgb,Image.new("RGB",img.size,rgba(p.get("color","00FF00"))[:3]))
            r,g,b = diff.split()
            alpha = ch.lighter(ch.lighter(r,g),b).point(lambda x:max(0,min(255,
                       (x-p.get("similarity",.15)*255)/max(.001,p.get("blend",.05)))))
        img.putalpha(ch.multiply(a,alpha))
        return img
    if k=="F05":
        r = radians(p["angle"])
        return direction(img,p["length"]*cos(r),p["length"]*sin(r))
    if k=="F06":
        out = img
        for i in range(1,7):
            z = 1+p["amount"]*i/6
            if p.get("mode")=="rotate":
                temp = img.rotate((z-1)*45)
            else:
                temp = img.transform(img.size,Image.Transform.AFFINE,(1/z,0,w*(1-1/z)/2,0,1/z,h*(1-1/z)/2),BIC)
            out = Image.blend(out,temp,1/(i+1))
        return out
    if k in ("unsharp","F07"):
        return enhance.Sharpness(img).enhance(1+p.get("la",.6))
    if k=="F08":
        return img.resize((max(1,w//p["width"]),max(1,h//p["height"]))).resize(img.size,Image.Resampling.NEAREST)
    if k in ("F09","F10","F11"):
        if k=="F09":
            m = rgb.convert("L").point(lambda x:255 if x>=255*p["threshold"] else 0)
            glow = Image.composite(rgb,Image.new("RGB",img.size),m).filter(flt.GaussianBlur(p["radius"]))
            rgb = ch.screen(rgb,glow)
        else:
            under = Image.new("RGBA",img.size,rgba(p.get("color","000000")))
            if k=="F10":
                x,y = p["offset"]
                m = shift(a,-x,-y).filter(flt.GaussianBlur(p["radius"]))
            else:
                m = a.filter(flt.MaxFilter(2*p["width"]+1))
            under.putalpha(m)
            under.alpha_composite(img)
            return under
    elif k in ("F12","vignette"):
        amt = p.get("amount",p.get("angle",.6))
        m = Image.radial_gradient("L").resize(img.size).point(lambda x:x*abs(amt))
        rgb = Image.composite(Image.new("RGB",img.size,"black" if amt>=0 else "white"),rgb,m)
    elif k in ("F13","noise"):
        rnd = Random(p.get("all_seed",1)+f)
        noise = Image.frombytes("L",img.size,rnd.randbytes(w*h)).convert("RGB")
        rgb = Image.blend(rgb,noise,p.get("alls",10)/100)
    elif k=="F16":
        ref = get(p["source"])
        def point(x,y):
            u,v = ref.getpixel((min(x,w-1),min(y,h-1)))[:2]
            return x+(u/127.5-1)*p["x"],y+(v/127.5-1)*p["y"]
        return mesh(img,point,8)
    elif k=="F17":
        return Image.merge("RGBA",[img.getchannel(i) for i in p["channels"]])
    elif k=="F18":
        # Composite previous samples of this source, without recursive echoes.
        out = img
        for i in range(1,p["count"]):
            prev = f+i*p["step"]
            if 0<=prev<c["length"]:
                out = Image.blend(out,get(None,prev),1/(i+1))
        return out
    elif k=="F19":
        out = empty(s)
        for i in range(p["x"]):
            for j in range(p["y"]):
                tile = ImageOps.mirror(img) if i%2 else img
                if j%2:
                    tile = ImageOps.flip(tile)
                x,y = round(i*w/p["x"]),round(j*h/p["y"])
                out.paste(tile.resize((round((i+1)*w/p["x"])-x,round((j+1)*h/p["y"])-y)),(x,y))
        return out
    elif k=="F20":
        return img
    elif k=="Y01":
        rgb = enhance.Brightness(rgb).enhance(2**p.get("exposure",0))
        rgb = enhance.Contrast(rgb).enhance(p.get("contrast",1))
        rgb = rgb.point(lambda v:v+255*p.get("brightness",0)+p.get("shadows",0)*2.55*(1-v/255)**2)
    elif k in ("Y02","Y06"):
        hue,sat,lum = rgb.convert("HSV").split()
        shifted = hue.point(lambda x:(x+p.get("hue",0)*255/360)%256)
        changed = Image.merge("HSV",(shifted,sat.point(lambda x:x*p.get("saturation",1)),lum)).convert("RGB")
        if k=="Y06":
            m = hue.point(lambda x:255 if abs((x*360/255-p["center"]+180)%360-180)<=p["half"] else 0)
            rgb = Image.composite(changed,rgb,m)
        else:
            rgb = changed
    elif k=="Y03":
        rgb = rgb.point(lambda x:255*max(0,min(1,(x/255-p["low"])/(p["high"]-p["low"])))**(1/p.get("gamma",1)))
    elif k=="Y04":
        pts = p["points"]
        def interpolate(x):
            for (a,v),(b,z) in zip(pts,pts[1:]):
                if a<=x/255<=b:
                    return 255*v+(x-255*a)*(z-v)/(b-a)
            return x
        channels = p.get("channels","RGB")
        rgb = Image.merge("RGB",[rgb.getchannel(b).point(interpolate) if b in channels else rgb.getchannel(b) for b in "RGB"])
    elif k in ("Y05","balance"):
        def correct(x,b):
            z = x/255
            return x+255*(p.get(b+"s",0)*(1-z)**2+p.get(b+"m",0)*4*z*(1-z)+p.get(b+"h",0)*z*z)
        rgb = Image.merge("RGB",[rgb.getchannel(b.upper()).point(lambda x:correct(x,b)) for b in "rgb"])
    elif k=="Y07":
        table = lut(p["path"],Path(p["path"]).stat().st_mtime_ns)
        rgb = Image.blend(rgb,rgb.filter(table),p.get("amount",1))
    elif k=="Y08":
        rgb = rgb.point(lambda x:255*(x/255)**p["gamma_in"])
        pair = p.get("input","709"),p.get("output","709")
        if pair[0]!=pair[1]:
            matrix = {("709","2020"):(.6274,.3293,.0433,0,.0691,.9195,.0114,0,.0164,.088,.8956,0),
                      ("2020","709"):(1.6605,-.5876,-.0729,0,-.1246,1.1329,-.0083,0,-.0182,-.1006,1.1188,0)}
            rgb = rgb.convert("RGB",matrix[pair])
        rgb = rgb.point(lambda x:255*(x/255)**(1/p["gamma_out"]))
    else:
        raise KeyError(k)
    rgb.putalpha(a)
    return rgb


def effects(s,c,img,f,get):
    d = c.get("props",{})
    chain = []
    if any(k in d for k in ("brightness","contrast")):
        chain.append(("Y01",d,{}))
    if any(k in d for k in ("hue","saturation")):
        chain.append(("Y02",d,{}))
    if d.get("blur"):
        chain.append(("F04",{"sigma":d["blur"]},{}))
    if d.get("pixelate",1)>1:
        chain.append(("F08",dict(width=d["pixelate"],height=d["pixelate"]),{}))
    if d.get("sharpen"):
        chain.append(("F07",{"la":d["sharpen"]},{}))
    if d.get("invert"):
        a = img.getchannel("A")
        img = ImageOps.invert(img.convert("RGB"))
        img.putalpha(a)
    from .properties import EFFECTS
    for item in c.get("effects",[]):
        name = item["name"]
        if item.get("bypass") or item.get("type",EFFECTS.get(name,["video"])[0])=="audio":
            continue
        chain.append((name,item.get("params",{}),item.get("region",{})))
    for name,params,region in chain:
        if not region.get("start",-1e12)<=f<region.get("stop",1e12):
            continue
        source=img.copy() if name in ("F02","F03","key") else img
        out = effect(source,name,params,get,s,c,f)
        img = Image.composite(out,img,mask(s,s["objects"][region["mask"]])) if "mask" in region else out
    return img


@color.retry_on_cpu
def track(s,p):
    # Translation-only block matching on luminance, anchored at the reference sample.
    canvas = Canvas()
    try:
        x,y,w,h = p["rect"]
        r = number(p.get("search",8),1,64,True)
        at = p.get("at",p["start"])
        def frame(n):
            return canvas.draw(s,n,only=p["id"]).convert("L")
        def patch(img,u,v):
            return img.crop((u,v,u+w,v+h)).resize((16,16))
        ref = patch(frame(at),x,y)
        result = [[at,0,0]]
        for frames in (range(at+1,p["stop"]),range(at-1,p["start"]-1,-1)):
            a,b = x,y
            for n in frames:
                img = frame(n)
                def costs():
                    for i in range(-r,r+1):
                        for j in range(-r,r+1):
                            diff = ch.difference(ref,patch(img,a+i,b+j))
                            yield sum(diff.tobytes()),i*i+j*j,a+i,b+j
                _,_,a,b = min(costs())
                result.append([n,a-x,b-y])
        return sorted(result)
    finally:
        canvas.close()


def motion(code,s,p,alloc):
    if code in ("X08","X09"):
        seq = s.setdefault("cameras" if code=="X08" else "lights",[])
        seq.append(p)
        return len(seq)
    c = t.get(s,p["id"])
    if code=="X01":
        from .sequence import assign
        return assign(s,"objects",p.get("data") or alloc("DATA"),{"track":track(s,p)})
    if code in ("X02","X03","X04"):
        if code=="X04" and "data" not in p:
            from .layers import shape
            fg = mask(s,s["objects"][p["foreground"]])
            if "background" in p:
                fg = ch.subtract(fg,mask(s,s["objects"][p["background"]]))
            x,y,u,v = fg.getbbox()
            data = track(s,dict(p,rect=[x,y,u-x,v-y]))
            path = p["foreground"]
            if "background" in p:
                path = shape("H10",s,dict(layer=p["id"],paths=[path,p["background"]],mode="subtract"),alloc)
            p["mask"] = shape("H12",s,dict(layer=p["id"],path=path,feather=p.get("feather",0)),alloc)
        else:
            data = s["objects"][p["data"]]["track"]
        if code=="X04":
            obj = s["objects"][p["mask"]]
            obj["trajectory"] = data
            return dict(mask=p["mask"],trajectory=data)
        for i,k in enumerate(("x","y"),1):
            points = []
            for j,row in enumerate(data):
                window = p.get("window",5)
                nearby = data[max(0,j-window):j+window+1]
                delta = row[i] if code=="X02" else sum(v[i] for v in nearby)/len(nearby)-row[i]
                points.append([row[0]-c["start"]+c["phase"],delta+c["props"].get(k,0)])
            c["keys"][k] = dict(points=points,easing="linear")
        c["tracking"] = True
        return c["keys"]
    if code=="X05":
        c["sampling"] = "flow"
        if p.get("fps"):
            from .sequence import edit
            edit("Q03",s,{"fps":p["fps"]},alloc)
        return s["fps"]
    key = {"X06":"motion","X07":"space3d","X10":"mesh","X11":"particles","X12":"lens"}[code]
    c[key] = p["angle"] if code=="X06" else p["coefficients"] if code=="X12" else p
    return c[key]
