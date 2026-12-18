"""Shared layers, paths, property curves and captions."""
from copy import deepcopy
from math import cos, sin, radians, pi, hypot
from random import Random
from . import timeline as t, properties as prop
from .media import number
from .sequence import assign, snapshot, view, edit as seq_edit


def value(s,c,k,f,stack=()):
    field = (c["id"],k)
    if field in stack:
        raise ValueError("属性循环")
    link = c.get("links",{}).get(k)
    if link:
        src = s["clips"][link["source"]]
        return link.get("offset",0)+link.get("factor",1)*value(s,src,link.get("source_field",k),
                f+c["start"]-src["start"],stack+(field,))
    v = c.get("props",{}).get(k,1 if k in ("scale","opacity","sx","sy") else 0)
    curve = c.get("keys",{}).get(k)
    if curve:
        u = f+c["phase"]
        pts = curve["points"]
        v = pts[0][1] if u<=pts[0][0] else pts[-1][1]
        for (a,x),(b,y) in zip(pts,pts[1:]):
            if a<=u<b:
                z = (u-a)/(b-a)
                mode = curve.get("segments",{}).get(str(a),curve["easing"])
                handles = curve.get("space",{}).get(str(a))
                if mode=="hold":
                    z = 0
                elif mode=="smooth":
                    z = z*z*(3-2*z)
                elif isinstance(mode,list):
                    (ax,ay),(bx,by) = mode
                    def cubic(r,l,h):
                        return 3*r*(1-r)**2*l+3*r*r*(1-r)*h+r**3
                    lo,hi = 0,1
                    for _ in range(18):
                        m = (lo+hi)/2
                        if cubic(m,ax,bx)<z:
                            lo=m
                        else:
                            hi=m
                    z = cubic(lo,ay,by)
                v = x+(y-x)*z
                if handles:
                    i,j = handles
                    v = x*(1-z)**3+3*(x+i)*z*(1-z)**2+3*(y+j)*z*z*(1-z)+y*z**3
                break
    for m in c.get("modulators",[]):
        if m["field"]==k:
            cycle = f*m["frequency"]/s["fps"]
            v += m["amplitude"]*(sin(2*pi*cycle) if "seed" not in m else
                                  Random(f"{m['seed']}/{int(cycle)}").uniform(-1,1))
    return v


def keys(code,s,p,alloc):
    c = s["clips"][p["id"]]
    field = p.get("field","x")
    phase = c.get("phase",0)
    at = p.get("at",0)+phase
    if code=="K01":
        return {"fields":prop.PROPS,"values":c.get("props",{}),"animated":list(c.get("keys",{}))}
    if code=="K02":
        return value(s,c,field,at-phase)
    curve = c.get("keys",{}).get(field,dict(points=[],easing="linear"))
    pts = {a:v for a,v in curve["points"]}
    if code=="K05":
        return {**curve,"points":[[a-phase,v] for a,v in pts.items()]}
    t.get(s,c["id"])
    if code=="K03":
        if "effect" in p:
            from .filters import processor
            return processor("E02",s,dict(id=c["id"],effect=p["effect"],params={field:p["value"]}),alloc)
        return prop.set_(s,alloc,c["id"],{field:p["value"]})
    if field not in prop.ANIMATED:
        raise ValueError("不支持动画字段")
    if code in ("K04","K07"):
        if code=="K07" and at not in pts:
            raise KeyError(at)
        pts[at] = p["value"]
    if code=="K06":
        dest = p["to"]+phase
        if dest in pts:
            raise ValueError("帧位重复")
        pts[dest] = pts.pop(at)
    if code=="K08":
        for n in p.get("times",[at-phase]):
            del pts[n+phase]
    if code in ("K09","K10"):
        if at not in pts:
            raise KeyError(at)
        if field=="gain":
            raise ValueError("增益曲线请使用 animate")
        curve.setdefault("segments" if code=="K09" else "space",{})[str(at)] = p["handles"] if code=="K10" else p["mode"]
    if code=="K11":
        dst = t.get(s,p["target"])
        offset = p["to"]+dst["phase"]-phase-p["start"]
        chosen = [[a+offset-dst["phase"],v] for a,v in pts.items() if p["start"]<=a-phase<p["stop"]]
        return prop.animate(s,alloc,dst["id"],field,chosen,curve["easing"])
    if code=="K12":
        a,b = p["start"]+phase,p["stop"]+phase
        selected = {n:pts.pop(n) for n in list(pts) if a<=n<=b}
        for n,v in selected.items():
            x = b-n if p.get("reverse") else n-a
            pts[a+round(x*p.get("factor",1))] = v+p.get("delta",0)
    if code=="K13":
        c.setdefault("links",{})[field] = p
        return value(s,c,field,0)
    if code=="K14":
        val = value(s,c,field,at-phase)
        del c["links"][field]
        c["keys"].pop(field,None)
        return prop.set_(s,alloc,c["id"],{field:val})
    if code=="K15":
        pts = {n+phase:value(s,c,field,n) for n in range(p["start"],p["stop"],number(p.get("step",1),1,integer=True))}
        c.get("links",{}).pop(field,None)
        c["modulators"] = [m for m in c.get("modulators",[]) if m["field"]!=field]
        curve = dict(easing="linear")
    for n,v in pts.items():
        number(n,integer=True)
        number(v,*prop.PROPS[field])
    curve["points"] = sorted([n,v] for n,v in pts.items())
    if pts:
        c["keys"][field] = curve
    else:
        c["keys"].pop(field,None)
    return curve


def layer(s,p,alloc,kind):
    c = dict(kind="video",layer=kind,track=p.get("track","V2"),start=p.get("start",0),length=p["length"],
             enabled=True, audio=False,offset=0,speed=1,reverse=False,phase=0,keys={},effects=[],props={})
    if kind=="solid":
        c["color"] = t.hexc(p.get("color","FFFFFF"))
    if kind=="nested":
        c.update(sequence=p["sequence"],audio=True)
    return t.put(s,alloc,c,p.get("id"))


def transform(s,c,f,point,inverse=False,seen=()):
    if c["id"] in seen:
        raise ValueError("父层循环")
    w,h = s["width"]/2,s["height"]/2
    def v(k):
        return value(s,c,k,f)
    x,y = w+v("x"),h+v("y")
    ax,ay = c.get("anchor",[w,h])
    sx,sy = v("scale")*v("sx"),v("scale")*v("sy")
    a = radians(v("rotation"))
    import math
    shear = math.tan(radians(v("skew")))
    def parent(pos):
        if not c.get("parent"):
            return pos
        q = s["clips"][c["parent"]]
        return transform(s,q,f+c["start"]-q["start"],pos,inverse,seen+(c["id"],))
    if inverse:
        u,b = parent(point)
        dx,dy = u-x,b-y
        j = -sin(a)*dx+cos(a)*dy
        return (cos(a)*dx+sin(a)*dy-j*shear)/sx+ax,j/sy+ay
    i,j = (point[0]-ax)*sx,(point[1]-ay)*sy
    i += shear*j
    return parent((x+cos(a)*i-sin(a)*j,y+sin(a)*i+cos(a)*j))


def layers(code,s,p,alloc):
    key = p.get("id")
    if code=="L01":
        if p["kind"] not in ("solid","null","shape","adjustment"):
            raise ValueError("solid / null / shape / adjustment")
        return layer(s,p,alloc,p["kind"])
    if code=="L15":
        ids = p["ids"]
        selected = [t.get(s,k) for k in ids]
        a,b = min(i["start"] for i in selected),max(t.end(i) for i in selected)
        q = snapshot(s)
        q["clips"] = {k:q["clips"][k] for k in ids}
        q["markers"] = {}
        for c in q["clips"].values():
            c["start"] -= a
            del s["clips"][c["id"]]
        name = assign(s,"sequences",p["sequence"],q)
        return layer(s,dict(sequence=name,start=a,length=b-a,track=p.get("track",selected[0]["track"]),id=key),alloc,"nested")
    if code=="L16":
        sub = view(s,p["sequence"])
        if sub is s or sub["fps"]!=s["fps"]:
            raise ValueError("子序列需要不同编号和相同帧率")
        p.setdefault("length",t.duration(sub))
        return layer(s,p,alloc,"nested")
    if code=="L19":
        axis = p["axis"]
        values = sorted([t.get(s,k) for k in p["ids"]],key=lambda c:c["props"].get(axis,0))
        for i,c in enumerate(values):
            z = i/max(1,len(values)-1)
            prop.set_(s,alloc,c["id"],{axis:p["from"]+(p.get("to",p["from"])-p["from"])*z})
        return p["ids"]
    if code=="L14":
        c = s["clips"][key]
        return transform(s,c,p.get("at",c["start"])-c["start"],p["point"],p.get("inverse",False))
    c = t.get(s,key)
    if code=="L17":
        del s["clips"][key]
        return seq_edit("C19",s,dict(sequence=c["sequence"],start=0,stop=c["length"],tracks=p["tracks"],at=c["start"]),alloc)
    if code=="L20":
        for dest in p["targets"]:
            dst = t.get(s,dest)
            for field in p["fields"]:
                for bucket in ("props","keys"):
                    if field in c[bucket]:
                        dst[bucket][field] = deepcopy(c[bucket][field])
        return p["targets"]
    if code=="L21":
        return prop.reset(s,alloc,key,p["fields"])
    if code=="L11":
        return t.track(s,alloc,c["track"],index=p["index"])
    if code=="L12":
        return t.trim(s,alloc,key,p["start"],p["stop"])
    if code=="L04" and "sx" in p:
        for field in ("sx","sy"):
            n = number(p[field],-8,8)
            if n==0:
                raise ValueError("零缩放")
            c["props"][field] = n
        return c["props"]
    if code=="L06":
        c["props"]["skew"] = number(p["skew"],-89,89)
        return p["skew"]
    if code in ("L02","L10","L13","L18","L22"):
        k = {"L02":"anchor","L10":"blend","L13":"parent","L18":"targets","L22":"corners"}[code]
        if code=="L18":
            if c.get("layer")!="adjustment":
                raise ValueError("请选择调整层")
            order = [tr["id"] for tr in s["tracks"]]
            if any(order.index(s["clips"][i]["track"])>=order.index(c["track"]) for i in p[k]):
                raise ValueError("调整层只能作用于下方层")
        c[k] = p[k]
        if code=="L13":
            transform(s,c,0,(0,0))
        return c[k]
    return prop.set_(s,alloc,key,{k:v for k,v in p.items() if k!="id"})


def shape(code,s,p,alloc):
    key = p.get("id")
    objects = s.setdefault("objects",{})
    if code in ("H14","H15"):
        c = t.get(s,key)
        if code=="H15":
            return c.pop("matte")
        c["matte"] = p
        return p
    if code in ("H01","H02","H10","H12","H18","H19","H20","H21"):
        c = t.get(s,p["layer"])
        if code=="H02":
            x,y = p["center"]
            a,b = [n/2 for n in p["size"]]
            if p["shape"]=="ellipse":
                p["points"] = [[x+a*cos(i*pi/32),y+b*sin(i*pi/32)] for i in range(64)]
            else:
                p["points"] = [[x-a,y-b],[x+a,y-b],[x+a,y+b],[x-a,y+b]]
            p["closed"] = True
        if code in ("H10","H18"):
            for child in p["paths"]:
                objects[child]["grouped"] = True
        if code=="H12":
            objects[p["path"]]["hidden"] = True
        key = assign(s,"objects",key or alloc("H"),dict(p,kind=code))
        c.setdefault("shapes",[]).append(key)
        return key
    obj = objects[key]
    host = t.get(s,obj["layer"])
    pts = obj.get("points",[])
    i = p.get("index",0)
    if code=="H03":
        a,b = pts[i],pts[(i+1)%len(pts)]
        pts.insert(i+1,[x+(y-x)*number(p["ratio"],0,1) for x,y in zip(a,b)])
    elif code=="H04":
        if "point" in p:
            pts[i] = p["point"]
        for k in ("in","out"):
            if k in p:
                obj.setdefault("handles",{}).setdefault(str(i),{})[k] = p[k]
    elif code=="H05":
        pts.pop(i)
    elif code=="H16":
        host["shapes"].remove(key)
        for child in obj.get("paths",[]):
            objects[child].pop("grouped",None)
        if obj["kind"]=="H12":
            objects[obj["path"]].pop("hidden",None)
        return objects.pop(key)
    elif code=="H17":
        host["shapes"].remove(key)
        host["shapes"].insert(i,key)
    elif code=="H24":
        pts.reverse()
    elif code=="H22":
        clone = deepcopy(obj)
        clone.update(expand=number(p["expand"],-100,100,True),hidden=False,grouped=False)
        new = assign(s,"objects",p.get("new_id") or alloc("PATH"),clone)
        host["shapes"].append(new)
        return new
    else:
        allowed = {"H06":["closed"],"H07":["fill"],"H08":["stroke","width"],"H09":["trim"],
                   "H11":["count","step","angle"],"H13":["expand","feather","mode","invert"],
                   "H23":["radius"]}[code]
        obj.update({k:p[k] for k in allowed if k in p})
    return obj


def titles(code,s,p,alloc):
    key = p.get("id")
    style = p.get("style",{})
    if isinstance(style,str):
        style = s["styles"][style]
    if code=="T01":
        prop.text_style(style)
        return assign(s,"styles",key or alloc("ST"),style)
    if code=="T10":
        return [c for c in s["clips"].values() if "text" in c and p.get("contains","") in c["text"]
                and p.get("track",c["track"])==c["track"]]
    if code=="T22":
        from .raster import text_image
        return {"bounds":text_image(s,s["clips"][key],p.get("at",0)).getbbox()}
    if code=="T23":
        return [titles("T02",s,dict(row,style=style,track=p.get("track","T1")),alloc) for row in p["rows"]]
    if code in ("T02","T08"):
        return (prop.title if code=="T02" else prop.subtitles)(s,alloc,**dict(p,style=style))
    if code=="T11":
        info = layer(s,p,alloc,"text")
        s["clips"][info["id"]].update(text=p["text"],style=deepcopy(style))
        return info
    if code=="T21":
        return seq_edit(code,s,p,alloc)
    if code=="T03":
        return prop.text(s,alloc,**p)
    if code=="T04":
        return t.trim(s,alloc,**p)
    if code in ("T06","T07","T12","T20"):
        items = [t.get(s,k) for k in p["ids"]]
        if code=="T06":
            a = items[0]
            a.update(text=p.get("join","").join(c["text"] for c in items),length=t.end(items[-1])-a["start"])
            for c in items[1:]:
                del s["clips"][c["id"]]
            return a["id"]
        for c in items:
            if code=="T07":
                c["start"] += p["delta"]
            if code=="T12":
                c["style"].update(style)
            if code=="T20":
                c.update(kind="video",layer="text",track=p["track"],props={},keys={},phase=0,effects=[],
                         audio=False,reverse=False,speed=1,offset=0)
        return p["ids"]
    c = t.get(s,key)
    if code=="T05":
        r = t.split(s,alloc,key,p["at"],p.get("right"))
        i = p["index"]
        c["text"],s["clips"][r["id"]]["text"] = c["text"][:i],c["text"][i:]
        return r
    if code in ("T18","T19"):
        c["reveal" if code=="T18" else "highlight"] = p
        return p
    if code=="T14":
        c["box_rect"] = p["rect"]
    c["style"].update(style)
    c["layout"] = True
    return c["style"]
