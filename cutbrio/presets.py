"""Versioned effect instances live on the clip, in the same transactions as ordinary edits."""
from copy import deepcopy
import json
from pathlib import Path
from . import timeline as tl
from .media import number

BANK = json.loads(Path(__file__).with_name("presets.json").read_text(encoding="utf-8"))
TRACKED = {19,48,185}
PAIRED = {20,23,49,53,63,170} | set(range(121,151))
TEMPORAL = {25,32,33,34,40,84,85,88,89,90,149,200}


def lookup(preset):
    key = str(preset)
    if key.isdigit():
        key = str(int(key))
    if key not in BANK:
        key = next((k for k,r in BANK.items() if r[0]==key),None)
    if key is None:
        raise ValueError("未知特效，请查询 presets")
    return int(key)


def presets(preset=None, category=None):
    """列 200 个特效的编号和名称，可按 category 筛选。传 preset 编号或中文名查参数和依赖。"""
    if preset is None:
        return {k:r[0] for k,r in BANK.items() if category is None or category==r[1]}
    k = lookup(preset)
    name,cat,detail = BANK[str(k)]
    needs = ["id"]
    if k in PAIRED:
        needs.append("source")
    if k in TRACKED:
        needs.append("data")
    return dict(preset=k,name=name,category=cat,description=detail,needs=needs,
                target="text" if 151<=k<=180 else "visual",
                example=dict(op="fx",preset=k,**{x:{"id":"clip","data":"trackData","source":"reference"}[x] for x in needs}),
                fields=tl.CATALOG["fx"],options=options(k),optional_source=k in (88,188,189,190,196))


def options(k):
    fields = ["easing","curves"]
    if k in (161,162,176):fields.append("ranges")
    if k in (177,178,197):fields.append("path")
    if 106<=k<=120 or k in (148,179):fields.append("count")
    if k in (25,40,84,88,89,90,149,200):fields.append("samples")
    if k in (27,44,45,51,52,53,54,55,71,99,47,48,191,193,194):fields.append("radius")
    if k==35:fields.append("beats")
    if k==18:fields.append("to")
    return fields


def point(x):
    if not isinstance(x,list) or len(x)!=2:
        raise ValueError("坐标需要 [x,y]，以画布宽高比例表示")
    return [number(v,0,1) for v in x]


def curve(points,lo,hi):
    if not isinstance(points,list) or not 1<=len(points)<=1024:
        raise ValueError("需要 1 至 1024 个关键帧")
    last=-1
    for f,v in points:
        if number(f,0,integer=True)<=last:
            raise ValueError("关键帧需严格升序")
        last=f
        number(v,lo,hi)


def validate_options(k,p):
    if not isinstance(p,dict) or set(p)-set(options(k)):
        raise ValueError(f"特效 {k} 的可选参数为 {options(k)}")
    for name,x in p.items():
        if name=="easing" and x not in ("linear","smooth","hold"):
            raise ValueError("easing 支持 linear/smooth/hold")
        if name=="count":number(x,1,512,True)
        if name=="samples":number(x,2,12,True)
        if name=="radius":number(x,.001,1)
        if name=="to":point(x)
        if name=="path":
            if not 2<=len(x)<=256:raise ValueError("路径需要 2 至 256 个坐标")
            for a in x:point(a)
        if name=="beats":
            if not x or sorted(set(x))!=x:raise ValueError("beats 需要升序帧号")
            for a in x:number(a,0,integer=True)
        if name=="ranges":
            if not x:raise ValueError("ranges 不能为空")
            for a,b,f,g in x:
                number(a,0,integer=True); number(b,a+1,integer=True)
                number(f,0,integer=True); number(g,f+1,integer=True)
        if name=="curves":
            for field,pts in x.items():
                if field not in ("strength","cx","cy","progress") and not (field=="radius" and "radius" in options(k)):
                    raise ValueError("曲线支持 strength/cx/cy/progress 和适用的 radius")
                curve(pts,.001 if field=="radius" else 0,1)


@tl.action("FX")
def fx(s,allocate,id,preset,start=0,length=None,strength=1,center=None,color=None,seed=1,
       source=None,data=None,params=None,instance=None,bypass=False):
    """添加特效。start 是片内帧，length 默认到片尾，strength 0..1，center 为相对坐标，color 为六位 RGB。"""
    c=tl.get(s,id)
    k=lookup(preset)
    if c["kind"]=="audio" or 151<=k<=180 and "text" not in c:
        raise ValueError("需要相应的视频或文字层")
    if type(bypass)!=bool:raise ValueError("bypass 需要布尔值")
    start=number(start,0,c["length"]-1,True)
    length=number(c["length"]-start if length is None else length,1,c["length"]-start,True)
    if k not in TRACKED and data is not None:raise ValueError("该效果不读取 data")
    if k in TRACKED and not s.get("objects",{}).get(data,{}).get("track"):
        raise ValueError("需要 X01 跟踪结果 data")
    if k in PAIRED and not source:raise ValueError("需要参考层 source")
    if source is not None:
        if k not in PAIRED|{88,188,189,190,196}:raise ValueError("该效果不读取 source")
        if s["clips"][source]["kind"]=="audio" or not s["clips"][source]["enabled"]:raise ValueError("参考层须为已启用的画面，可将参考轨静音")
    params={} if params is None else params
    validate_options(k,params)
    inst=instance or allocate("FX")
    if 121<=k<=150 and length<2:raise ValueError("转场至少需要两帧")
    items=c.setdefault("vfx",[])
    if not tl.ID.fullmatch(inst) or any(x["instance"]==inst for x in items):
        raise ValueError("特效实例编号无效或重复")
    obj=dict(instance=inst,preset=k,start=start,length=length,phase=c.get("phase",0),
             strength=number(strength,0,1),center=point([.5,.5] if center is None else center),
             seed=number(seed,0,2147483647,True),color=tl.hexc(color or (
             "FF7328" if k==150 else "FFFFFF" if k in (186,188,163,164) else "FFD663")),
             source=source,data=data,params=deepcopy(params),bypass=bypass)
    items.append(obj)
    return dict(obj,id=id,name=BANK[str(k)][0])


def locate(c,instance):
    items=c.get("vfx",[])
    for i,item in enumerate(items):
        if item["instance"]==instance:return i,item
    raise KeyError(instance)


def local(c,obj):
    r=deepcopy(obj)
    r["start"]+=r.pop("phase")-c.get("phase",0)
    return r


@tl.action("FX")
def fx_change(s,allocate,id,instance,changes,index=None):
    """局部修改或重排一个实例，changes 可含 bypass、length、strength、params 等。index 从 0 开始。"""
    c=tl.get(s,id)
    i,old=locate(c,instance)
    if set(changes)-set(old) or set(changes)&{"phase","instance"}:
        raise ValueError("未知或只读的特效字段")
    obj=local(c,old)
    if "params" in changes:
        obj["params"].update(changes["params"])
    obj.update({k:v for k,v in changes.items() if k!="params"})
    # Preserve the original envelope on either side of a split.
    keep=not set(changes)&{"start","length"}
    if keep:obj.update(start=0,length=c["length"])
    chain=c["vfx"]
    chain.pop(i)
    fx(s,allocate,id,**obj)
    item=chain.pop()
    if keep:
        for field in ("start","phase","length"):item[field]=old[field]
    chain.insert(i if index is None else number(index,0,len(chain),True),item)
    return local(c,item)


@tl.action("FX")
def fx_remove(s,allocate,id,instance):
    """从片段删除单个特效实例。"""
    c=tl.get(s,id)
    i,_=locate(c,instance)
    c["vfx"].pop(i)
    if not c["vfx"]:del c["vfx"]
    return instance


@tl.action("FX")
def fx_save(s,allocate,id,name):
    """将片段上的整组特效保存为工程配方，保留相对时长与绑定。"""
    c=tl.get(s,id)
    entries=[local(c,o) for o in c.get("vfx",[])]
    if not entries or not tl.ID.fullmatch(name):raise ValueError("需要有效配方名和特效")
    s.setdefault("recipes",{})[name]=dict(length=c["length"],items=entries,version=1)
    return name


@tl.action("FX")
def fx_load(s,allocate,id,name,bindings=None):
    """把工程配方缩放到目标片长，可用 bindings 替换参考层及跟踪数据编号。"""
    recipe=s["recipes"][name]
    length=tl.get(s,id)["length"]
    scale=length/recipe["length"]
    result=[]
    for item in deepcopy(recipe["items"]):
        item.pop("instance")
        for key in ("source","data"):
            item[key]=(bindings or {}).get(item[key],item[key])
        end=min(length,round((item["start"]+item["length"])*scale))
        item["start"]=min(length-1,max(0,round(item["start"]*scale)))
        item["length"]=max(1,end-item["start"])
        params=item["params"]
        for key,pts in params.get("curves",{}).items():
            params["curves"][key]=[[f,v] for f,v in {round(f*scale):v for f,v in pts}.items()]
        if "beats" in params:params["beats"]=sorted({round(f*scale) for f in params["beats"]})
        if "ranges" in params:
            params["ranges"]=[[a,b,round(f*scale),max(round(f*scale)+1,round(g*scale))] for a,b,f,g in params["ranges"]]
        result.append(fx(s,allocate,id,**item))
    return result


def at(points,t,easing="linear"):
    for (x,y),(a,b) in zip(points,points[1:]):
        if t<a:
            z=max(0,(t-x)/(a-x))
            if easing=="smooth":z=z*z*(3-2*z)
            if easing=="hold":z=0
            return y+(b-y)*z
    return points[-1][1]


def active(c,frame):
    for item in c.get("vfx",[]):
        f=frame+c.get("phase",0)-item["phase"]-item["start"]
        if not item["bypass"] and 0<=f<item["length"]:
            yield item,f


def reference(s,c,item):
    """Resolve overlapping reference or an adjacent clip's real source handles."""
    other=s["clips"][item["source"]]
    a=c["start"]+item["start"]+item["phase"]-c.get("phase",0)
    b=a+item["length"]
    if other["start"]<=a and b<=tl.end(other):return other
    if (121<=item["preset"]<=150 and other["start"]==b and "asset" in other
        and not other.get("reverse") and not other.get("mapping")):
        off=other["offset"]-item["length"]*other["speed"]/s["fps"]
        if off>=-1e-7 or s["assets"][other["asset"]]["kind"]=="image":
            return dict(other,start=a,length=other["length"]+item["length"],offset=max(0,off),
                        phase=other["phase"]-item["length"])
    raise ValueError("参考层必须覆盖效果区间，或后片需有足够的前置源帧")

# Open only numeric parameters with known units and safe ranges.
SCALARS = {"sigma":(0,100),"length":(0,4096),"angle":(-360,360),"amount":(-.95,1),
           "threshold":(0,1),"radius":(0,100),"exposure":(-10,10),"brightness":(-1,1),
           "contrast":(0,3),"saturation":(0,3),"hue":(-360,360),"x":(-8192,8192),"y":(-8192,8192),
           "low":(0,1),"high":(0,1),"alls":(0,100),"la":(-1,2)}
LIMITS = {"sx":(.01,8),"sy":(.01,8),"skew":(-89,89),"blur":(0,100),"sharpen":(-1,1.5),
          "brightness":(-1,1),"contrast":(0,3),"saturation":(0,3),"hue":(-360,360),"pixelate":(1,128),
          "lens.0":(-4,4),"lens.1":(-4,4),"rotation.0":(-89,89),"rotation.1":(-89,89),
          "rotation.2":(-360,360),"camera.lens":(1,500),"trim.start":(0,1),"trim.end":(0,1),
          "feather":(0,100),"expand":(-100,100)}


@tl.action("FX")
def parameter(s,allocate,id,field,points,easing="linear",effect=None,path=None):
    """驱动数值属性、已有滤镜参数或路径。points 是片内 [帧,值] 数组，空数组移除指定曲线。"""
    c=tl.get(s,id)
    if c["kind"]!="video" or easing not in ("linear","smooth","hold") or effect and path:
        raise ValueError("需要视频层和支持的插值方式")
    if effect:
        fx=next((x for x in c.get("effects",[]) if x.get("effect")==effect),None)
        if not fx or fx.get("type")=="audio":raise ValueError("找不到画面滤镜")
        name=fx["name"]
        allowed={"F01":"amount","F03":"low high","F04":"sigma","blur":"sigma","F05":"length angle",
                 "F06":"amount","F07":"la","F08":"width height","F09":"radius threshold","F10":"radius",
                 "F11":"width","F12":"amount","F13":"alls","F16":"x y","Y01":"brightness contrast exposure",
                 "Y02":"saturation hue","Y06":"saturation hue","Y07":"amount"}
        if field not in allowed.get(name,"").split():raise ValueError(f"{name} 不支持动画参数 {field}")
        lo,hi=SCALARS.get(field,(1,32 if name=="F11" else 1024))
        if name in ("F01","Y07"):lo=0
    else:
        lo,hi=LIMITS[field]
        if field.startswith("trim.") or field in ("feather","expand"):
            if not path or s["objects"][path]["layer"]!=id:raise ValueError("需要同层的路径")
        elif path:raise ValueError("非路径属性不能指定 path")
        if field.startswith("rotation.") and "space3d" not in c:raise ValueError("请先使用 X07")
        if field=="camera.lens" and not s.get("cameras"):raise ValueError("请先使用 X08")
    key=".".join((effect or "",path or "",field))
    curves=c.setdefault("parameter_curves",{})
    if points==[]:
        del curves[key]
        if not curves:del c["parameter_curves"]
        return key
    curve(points,lo,hi)
    curves[key]=dict(field=field,points=points,easing=easing,effect=effect,path=path,phase=c["phase"])
    return curves[key]


def evaluate(s,c,f):
    """Apply curves to frame-local copies. Never mutate the saved project."""
    c=deepcopy(c)
    for item in c["parameter_curves"].values():
        field=item["field"]
        v=at(item["points"],f+c["phase"]-item["phase"],item["easing"])
        if field in ("width","height","pixelate","expand"):v=round(v)
        if item["effect"]:
            fx=next((x for x in c["effects"] if x.get("effect")==item["effect"]),None)
            if fx:fx["params"][field]=v
        elif item["path"]:
            path=item["path"]
            obj=deepcopy(s["objects"][path])
            if field.startswith("trim."):
                obj.setdefault("trim",[0,1])[int(field=="trim.end")]=v
            else:obj[field]=v
            s=dict(s,objects={**s["objects"],path:obj})
        elif field.startswith("lens."):c.setdefault("lens",[0,0])[int(field[-1])]=v
        elif field.startswith("rotation."):c["space3d"]["rotation"][int(field[-1])]=v
        elif field=="camera.lens":s=dict(s,cameras=[dict(cam,lens=v) for cam in s["cameras"]])
        else:c["props"][field]=v
    return s,c
